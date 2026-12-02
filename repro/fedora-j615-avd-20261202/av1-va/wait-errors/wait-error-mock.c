
#include <assert.h>
#include <errno.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define VAStatus int
#define VA_STATUS_SUCCESS 0
#define VA_STATUS_ERROR_OPERATION_FAILED 1
#define VA_STATUS_ERROR_ALLOCATION_FAILED 2
#define V4L2R_POLL_TIMEOUT_MS 500
enum { VIDEO_MAX_PLANES=8 };
struct v4l2r_context;
struct v4l2r_surface { int capture_index; unsigned nb_planes; int dmabuf_fd[8]; unsigned id; struct v4l2r_context *ctx; };
struct v4l2r_capture_buffer { struct v4l2r_surface *surface; uint64_t last_ref_seq; };
struct v4l2r_context { void *drv; struct v4l2r_capture_buffer captures[2]; int video_fd; struct { int type; } capture_format; uint64_t completed,queued_capture; };
static int poll_result=1, poll_events=POLLOUT,poll_calls, sync_result, ref_result, sync_calls,ref_calls,prep_result;
static int find_cap(struct v4l2r_context *ctx){(void)ctx;return 0;}
static int capture_buffer_new(struct v4l2r_context *ctx){(void)ctx;return 0;}
static int v4l2r_surface_prepare(void *d,struct v4l2r_surface *s,bool b){(void)d;(void)s;(void)b;return prep_result;}
static void capture_buffer_cleanup(struct v4l2r_capture_buffer *c){c->surface->capture_index=-1;c->surface->ctx=NULL;c->surface=NULL;}
static void v4l2r_reap_capture(struct v4l2r_context *ctx){(void)ctx;}
static uint64_t v4l2r_now_ns(void){return 0;}
static int v4l2r_sync_capture(struct v4l2r_context *ctx,int index){(void)ctx;(void)index;sync_calls++;return sync_result;}
static int v4l2r_wait_completed(struct v4l2r_context *ctx,uint64_t t){(void)ctx;(void)t;ref_calls++;return ref_result;}
#define v4l2r_log(...) ((void)0)
#define v4l2r_trace(...) ((void)0)
static int mock_poll(struct pollfd *p,nfds_t n,int timeout){assert(n==1);assert(timeout==V4L2R_POLL_TIMEOUT_MS);poll_calls++;p->revents=poll_events;errno=EINTR;return poll_result;}
#define poll mock_poll
static void dequeue_completed_buffers(struct v4l2r_context *ctx,int t){(void)ctx;(void)t;}
static int dequeue_buffer(struct v4l2r_context *ctx,int t){(void)t;ctx->completed++;ctx->queued_capture=0;return 0;}

static int capture_wait_readers(struct v4l2r_capture_buffer *capture)
{
	for (unsigned int i = 0; i < capture->surface->nb_planes; i++) {
		struct pollfd pfd = {
			.fd = capture->surface->dmabuf_fd[i],
			.events = POLLOUT,
		};

		if (capture->surface->dmabuf_fd[i] < 0)
			continue;

		int ret = poll(&pfd, 1, V4L2R_POLL_TIMEOUT_MS);
		if (ret < 0)
			return -errno;
		if (!ret)
			return -ETIMEDOUT;
		if ((pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) ||
		    !(pfd.revents & POLLOUT))
			return -EIO;
	}

	return 0;
}
static VAStatus capture_buffer_bind(struct v4l2r_context *ctx,
			       struct v4l2r_surface *surface)
{
	int index = surface->capture_index;
	VAStatus status;

	/* Refresh the completion counter with anything already finished. */
	v4l2r_reap_capture(ctx);

	if (index < 0) {
		/* First decode into this surface: recycle a buffer orphaned by
		 * a destroyed surface, or grow the pool. */
		bool recycled = true;

		index = find_cap(ctx);
		if (index < 0) {
			recycled = false;
			index = capture_buffer_new(ctx);
			if (index < 0)
				return VA_STATUS_ERROR_ALLOCATION_FAILED;
		}

		ctx->captures[index].surface = surface;
		surface->ctx = ctx;
		surface->capture_index = index;

		/*
		 * prepare the surface after setting ctx and index so it uses
		 * the selected pixelformat
		 */
		status = v4l2r_surface_prepare(ctx->drv, surface, false);
		if (status != VA_STATUS_SUCCESS) {
			capture_buffer_cleanup(&ctx->captures[index]);
			return status;
		}

		v4l2r_trace("bind surface 0x%08x -> CAPTURE buffer #%d (%s)\n",
			  surface->id, index, recycled ? "recycled" : "new");
	}

	/* Do not overwrite the buffer while its own last decode is in flight,
	 * while any frame still references its current contents, or while
	 * the format converter is still reading it. */
	uint64_t t0 = v4l2r_now_ns();
	status = v4l2r_sync_capture(ctx, index);
	if (status != VA_STATUS_SUCCESS)
		return status;
	uint64_t t1 = v4l2r_now_ns();
	status = v4l2r_wait_completed(ctx, ctx->captures[index].last_ref_seq);
	if (status != VA_STATUS_SUCCESS)
		return status;
	uint64_t t2 = v4l2r_now_ns();

	/*
	 * The decoder writes into this buffer and the kernel offers no implicit
	 * synchronisation against an external consumer of the exported dma-buf.
	 * When a GPU is sampling it (e.g. mpv --vo=gpu importing the dma-buf as
	 * an EGL image), reuse would race the decode against the still in-flight
	 * read and tear the picture. POLLOUT on a dma-buf blocks until every
	 * fence on its reservation - including the GPU's read fence - signals, so
	 * wait for readers to finish before handing the buffer back to decode.
	 * No-op for a buffer never exported (fd < 0) or already idle.
	 */
	int ret = capture_wait_readers(&ctx->captures[index]);
	if (ret < 0) {
		v4l2r_log("failed waiting for CAPTURE buffer %d readers: %s\n",
			  index, strerror(-ret));
		return VA_STATUS_ERROR_OPERATION_FAILED;
	}
	uint64_t t3 = v4l2r_now_ns();

	v4l2r_trace("bind wait (surface 0x%08x buf #%d): sync %.2f refwait %.2f "
		    "readers %.2f ms\n", surface->id, index,
		    (t1 - t0) / 1e6, (t2 - t1) / 1e6, (t3 - t2) / 1e6);

	return VA_STATUS_SUCCESS;
}
static int wait_completed_locked(struct v4l2r_context *ctx, uint64_t target)
{
	struct pollfd pollfd = {
		.fd = ctx->video_fd,
		.events = POLLIN,
	};

	if (ctx->queued_capture)
		dequeue_completed_buffers(ctx, ctx->capture_format.type);

	/* Dequeue CAPTURE buffers in order until enough frames have completed.
	 * Completion is in submission order, so this drains exactly the frames
	 * submitted up to the target sequence. */
	while (ctx->completed < target && ctx->queued_capture) {
		int ret = poll(&pollfd, 1, V4L2R_POLL_TIMEOUT_MS);
		if (ret <= 0)
			return -EIO;

		ret = dequeue_buffer(ctx, ctx->capture_format.type);
		if (ret < 0 && ret != -EAGAIN)
			return ret;
	}

	return ctx->completed >= target ? 0 : -EIO;
}

int main(void){
 struct v4l2r_context ctx={0};
 struct v4l2r_surface surf={.capture_index=0,.nb_planes=1,.dmabuf_fd={7},.ctx=&ctx};
 ctx.captures[0].surface=&surf;
 assert(capture_wait_readers(&ctx.captures[0])==0);
 poll_result=0;assert(capture_wait_readers(&ctx.captures[0])==-ETIMEDOUT);
 poll_result=-1;assert(capture_wait_readers(&ctx.captures[0])==-EINTR);
 poll_result=1;poll_events=POLLERR|POLLOUT;assert(capture_wait_readers(&ctx.captures[0])==-EIO);
 poll_events=POLLHUP;assert(capture_wait_readers(&ctx.captures[0])==-EIO);
 poll_events=POLLNVAL;assert(capture_wait_readers(&ctx.captures[0])==-EIO);
 poll_events=POLLIN;assert(capture_wait_readers(&ctx.captures[0])==-EIO);
 poll_events=POLLOUT;surf.dmabuf_fd[0]=-1;poll_calls=0;assert(capture_wait_readers(&ctx.captures[0])==0&&poll_calls==0);
 surf.dmabuf_fd[0]=7;
 sync_result=VA_STATUS_ERROR_OPERATION_FAILED;poll_calls=ref_calls=0;
 assert(capture_buffer_bind(&ctx,&surf)==VA_STATUS_ERROR_OPERATION_FAILED&&poll_calls==0&&ref_calls==0);
 sync_result=0;ref_result=VA_STATUS_ERROR_OPERATION_FAILED;poll_calls=0;
 assert(capture_buffer_bind(&ctx,&surf)==VA_STATUS_ERROR_OPERATION_FAILED&&poll_calls==0);
 ref_result=0;poll_result=0;assert(capture_buffer_bind(&ctx,&surf)==VA_STATUS_ERROR_OPERATION_FAILED);
 poll_result=1;assert(capture_buffer_bind(&ctx,&surf)==VA_STATUS_SUCCESS);
 surf.capture_index=-1;prep_result=VA_STATUS_ERROR_ALLOCATION_FAILED;
 assert(capture_buffer_bind(&ctx,&surf)==VA_STATUS_ERROR_ALLOCATION_FAILED&&surf.ctx==NULL&&surf.capture_index==-1&&ctx.captures[0].surface==NULL);
 ctx.completed=0;ctx.queued_capture=0;assert(wait_completed_locked(&ctx,1)==-EIO);
 ctx.queued_capture=1;poll_result=0;assert(wait_completed_locked(&ctx,1)==-EIO);
 poll_result=1;assert(wait_completed_locked(&ctx,1)==0&&ctx.completed==1);
 ctx.completed=0;ctx.queued_capture=1;assert(wait_completed_locked(&ctx,2)==-EIO&&ctx.completed==1);
 puts("WAIT_ERROR_MOCK_PASS: 17 assertions groups, extracted production functions");
}
