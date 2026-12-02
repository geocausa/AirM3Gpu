#include <stdbool.h>
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <linux/v4l2-controls.h>
static bool avd_av1_intra_frame(const struct v4l2_ctrl_av1_frame *frame)
{
	return frame->frame_type == V4L2_AV1_KEY_FRAME ||
	       frame->frame_type == V4L2_AV1_INTRA_ONLY_FRAME;
}

static int avd_av1_validate_ref_indices(const struct v4l2_ctrl_av1_frame *frame)
{
	int i;

	if (frame->primary_ref_frame > V4L2_AV1_REFS_PER_FRAME)
		return -EINVAL;
	if (avd_av1_intra_frame(frame))
		return 0;
	for (i = 0; i < V4L2_AV1_REFS_PER_FRAME; i++)
		if (frame->ref_frame_idx[i] < 0 ||
		    frame->ref_frame_idx[i] >= V4L2_AV1_TOTAL_REFS_PER_FRAME)
			return -EINVAL;

	return 0;
}


int main(void) {
 struct v4l2_ctrl_av1_frame f={0};
 unsigned int n=0;
 for (int type=0;type<4;type++) {
  f.frame_type=type;
  for (int i=0;i<V4L2_AV1_REFS_PER_FRAME;i++) f.ref_frame_idx[i]=i;
  for (int primary=0;primary<256;primary++) {
   f.primary_ref_frame=primary;
   assert((avd_av1_validate_ref_indices(&f)==0)==(primary<=7));n++;
  }
  f.primary_ref_frame=7;
  for(int slot=0;slot<7;slot++) {
   for(int val=-128;val<=127;val++) {
    f.ref_frame_idx[slot]=val;
    bool intra=type==0||type==2;
    assert((avd_av1_validate_ref_indices(&f)==0)==(intra||(val>=0&&val<8)));n++;
   }
   f.ref_frame_idx[slot]=slot;
  }
 }
 printf("AV1_REF_VALIDATION_PASS %u controls\n",n);
}
