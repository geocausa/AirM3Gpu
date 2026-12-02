#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>
#include <xf86drm.h>
int main(void){int fd=open("/dev/null",O_RDWR);assert(fd>=0);struct drm_gem_close q={.handle=1};errno=0;int r=drmIoctl(fd,DRM_IOCTL_GEM_CLOSE,&q);assert(r==-1&&errno==ENOTTY);errno=0;assert(poll(NULL,0,1)==0);close(fd);puts("FORWARD_PASS");}
