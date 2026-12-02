#define _GNU_SOURCE
#include <wayland-client.h>
#include <wayland-egl.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include "xdg-shell-client.h"
#include "presentation-time-client.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
#include <poll.h>
#include <time.h>
#include <errno.h>

static struct wl_display *display;
static struct wl_compositor *compositor;
static struct wl_shm *shm;
static struct xdg_wm_base *wm;
static struct wp_presentation *presentation;
static struct wl_surface *surface;
static struct xdg_surface *xs;
static struct xdg_toplevel *top;
static int width=960,height=540,configured,done,ready=1,commits,frames,presented,discarded;
static int64_t end_ns;
static EGLDisplay ed; static EGLSurface es; static EGLContext ec; static struct wl_egl_window *ew;
static int64_t mono(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (int64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void draw(void);
static void frame(void *d,struct wl_callback *cb,uint32_t ms){(void)d;wl_callback_destroy(cb);frames++;printf("FRAME %u %lld\n",ms,(long long)mono());ready=1;}
static const struct wl_callback_listener fl={frame};
static void sync_output(void *d,struct wp_presentation_feedback *f,struct wl_output *o){(void)d;(void)f;(void)o;}
static void report(void *d,struct wp_presentation_feedback *f,uint32_t hi,uint32_t lo,uint32_t ns,uint32_t refresh,uint32_t shi,uint32_t slo,uint32_t flags){
 (void)d;presented++;printf("PRESENT %llu %u %llu %u\n",(unsigned long long)((((uint64_t)hi<<32)|lo)*1000000000ull+ns),refresh,(unsigned long long)(((uint64_t)shi<<32)|slo),flags);wp_presentation_feedback_destroy(f);
}
static void discard(void *d,struct wp_presentation_feedback *f){(void)d;discarded++;printf("DISCARD\n");wp_presentation_feedback_destroy(f);}
static const struct wp_presentation_feedback_listener pl={sync_output,report,discard};
static void draw(void){
 if(!configured||!ready||done||mono()>=end_ns)return;
 ready=0;commits++;
 glViewport(0,0,width,height);
 glClearColor((commits*7u&255u)/255.0f,(commits*3u&255u)/255.0f,(commits*11u&255u)/255.0f,1);
 glClear(GL_COLOR_BUFFER_BIT);
 struct wl_callback *cb=wl_surface_frame(surface);wl_callback_add_listener(cb,&fl,NULL);
 struct wp_presentation_feedback *f=wp_presentation_feedback(presentation,surface);wp_presentation_feedback_add_listener(f,&pl,NULL);
 if(!eglSwapBuffers(ed,es)){fprintf(stderr,"eglSwapBuffers failed %x\n",eglGetError());done=2;}

}
static void ping(void*d,struct xdg_wm_base*w,uint32_t s){(void)d;xdg_wm_base_pong(w,s);}
static const struct xdg_wm_base_listener wml={ping};
static void clockid(void*d,struct wp_presentation*p,uint32_t c){(void)d;(void)p;printf("CLOCK %u\n",c);}
static const struct wp_presentation_listener pcl={clockid};
static void cfg(void*d,struct xdg_surface*x,uint32_t s){(void)d;xdg_surface_ack_configure(x,s);configured=1;}
static const struct xdg_surface_listener xl={cfg};
static void topcfg(void*d,struct xdg_toplevel*t,int32_t w,int32_t h,struct wl_array*a){(void)d;(void)t;(void)a; if(w>0&&h>0){width=w;height=h;if(ew)wl_egl_window_resize(ew,w,h,0,0);}}
static void closewin(void*d,struct xdg_toplevel*t){(void)d;(void)t;done=1;}
static const struct xdg_toplevel_listener tl={.configure=topcfg,.close=closewin};
static void global(void*d,struct wl_registry*r,uint32_t n,const char*i,uint32_t v){
 (void)d;
 if(!strcmp(i,"wl_compositor"))compositor=wl_registry_bind(r,n,&wl_compositor_interface,v<4?v:4);
 else if(!strcmp(i,"wl_shm"))shm=wl_registry_bind(r,n,&wl_shm_interface,1);
 else if(!strcmp(i,"xdg_wm_base")){wm=wl_registry_bind(r,n,&xdg_wm_base_interface,1);xdg_wm_base_add_listener(wm,&wml,NULL);}
 else if(!strcmp(i,"wp_presentation")){presentation=wl_registry_bind(r,n,&wp_presentation_interface,1);wp_presentation_add_listener(presentation,&pcl,NULL);}
}
static void gone(void*d,struct wl_registry*r,uint32_t n){(void)d;(void)r;(void)n;}
static const struct wl_registry_listener rl={global,gone};
int main(int argc,char**argv){
 int fullscreen=argc>1&&!strcmp(argv[1],"full");
 if(fullscreen){width=1920;height=1200;}
 display=wl_display_connect(NULL);if(!display)return 1;
 struct wl_registry*r=wl_display_get_registry(display);wl_registry_add_listener(r,&rl,NULL);
 wl_display_roundtrip(display);if(!compositor||!shm||!wm||!presentation)return 2;
 wl_display_roundtrip(display);
 surface=wl_compositor_create_surface(compositor);xs=xdg_wm_base_get_xdg_surface(wm,surface);xdg_surface_add_listener(xs,&xl,NULL);
 top=xdg_surface_get_toplevel(xs);xdg_toplevel_add_listener(top,&tl,NULL);xdg_toplevel_set_title(top,"M3 presentation cadence");
 if(fullscreen){wl_surface_set_buffer_scale(surface,1);xdg_toplevel_set_fullscreen(top,NULL);}
 wl_surface_commit(surface);
 while(!configured&&!done){if(wl_display_dispatch(display)<0)return 9;}
 ed=eglGetDisplay((EGLNativeDisplayType)display);if(!eglInitialize(ed,NULL,NULL)||!eglBindAPI(EGL_OPENGL_ES_API))return 10;
 EGLint attrs[]={EGL_SURFACE_TYPE,EGL_WINDOW_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_NONE};
 EGLConfig config;EGLint n=0;if(!eglChooseConfig(ed,attrs,&config,1,&n)||n!=1)return 11;
 EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE};
 ec=eglCreateContext(ed,config,EGL_NO_CONTEXT,ca);ew=wl_egl_window_create(surface,width,height);es=eglCreateWindowSurface(ed,config,(EGLNativeWindowType)ew,NULL);
 if(ec==EGL_NO_CONTEXT||es==EGL_NO_SURFACE||!eglMakeCurrent(ed,es,es,ec)||!eglSwapInterval(ed,1))return 12;
 printf("RENDERER %s\nSIZE %d %d\n",glGetString(GL_RENDERER),width,height);
 end_ns=mono()+10000000000ll;
 while(!done&&mono()<end_ns+500000000ll){
  if(wl_display_dispatch_pending(display)<0)return 4;
  draw();
  if(wl_display_flush(display)<0&&errno!=EAGAIN)return 5;
  struct pollfd p={wl_display_get_fd(display),POLLIN,0};int ret=poll(&p,1,100);
  if(ret>0&&p.revents&POLLIN){if(wl_display_dispatch(display)<0)return 6;}
  else if(ret<0&&errno!=EINTR)return 7;
 }
 printf("SUMMARY %d %d %d %d\n",commits,frames,presented,discarded);
 eglMakeCurrent(ed,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);eglDestroySurface(ed,es);eglDestroyContext(ed,ec);wl_egl_window_destroy(ew);eglTerminate(ed);wl_display_disconnect(display);return presented>100&&done!=2?0:8;
}
