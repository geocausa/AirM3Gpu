/* Read-only topology/capability model of the proposed Firefox RDD policy.
 * No stream-on, request allocation, or camera image capture. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <dirent.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/ioctl.h>
#include <linux/media.h>
#include <linux/videodev2.h>

int main(void)
{
    DIR *dir;
    struct dirent *entry;
    dev_t m2m[256];
    unsigned int n=0;
    dir=opendir("/dev");
    if(!dir) return 1;
    while((entry=readdir(dir))) {
        char path[512];
        struct v4l2_capability cap={0};
        struct stat st;
        int fd, allow;
        if(strncmp(entry->d_name,"video",5)) continue;
        snprintf(path,sizeof(path),"/dev/%s",entry->d_name);
        fd=open(path,O_RDWR|O_NONBLOCK|O_CLOEXEC);
        if(fd<0) continue;
        if(ioctl(fd,VIDIOC_QUERYCAP,&cap)<0) {close(fd);continue;}
        allow=!!(cap.device_caps&(V4L2_CAP_VIDEO_M2M|V4L2_CAP_VIDEO_M2M_MPLANE));
        printf("VIDEO %s driver=%s caps=%08x allowed=%d\n",path,cap.driver,cap.device_caps,allow);
        if(allow && fstat(fd,&st)==0 && S_ISCHR(st.st_mode)) {
            if(n==256) {close(fd);closedir(dir);return 2;}
            m2m[n++]=st.st_rdev;
        }
        close(fd);
    }
    closedir(dir);
    dir=opendir("/dev"); if(!dir) return 1;
    while((entry=readdir(dir))) {
        char path[512];
        struct media_v2_topology topology={0};
        struct media_v2_interface *interfaces;
        uint32_t count;
        int fd,allow=0;
        if(strncmp(entry->d_name,"media",5)) continue;
        snprintf(path,sizeof(path),"/dev/%s",entry->d_name);
        fd=open(path,O_RDWR|O_NONBLOCK|O_CLOEXEC);
        if(fd<0) continue;
        if(ioctl(fd,MEDIA_IOC_G_TOPOLOGY,&topology)<0 ||
           !topology.num_interfaces || topology.num_interfaces>256) {close(fd);continue;}
        count=topology.num_interfaces;
        interfaces=calloc(count,sizeof(*interfaces));
        if(!interfaces) {close(fd);closedir(dir);return 2;}
        memset(&topology,0,sizeof(topology));
        topology.num_interfaces=count;
        topology.ptr_interfaces=(uintptr_t)interfaces;
        if(ioctl(fd,MEDIA_IOC_G_TOPOLOGY,&topology)<0) {free(interfaces);close(fd);continue;}
        close(fd);
        for(uint32_t i=0;i<count && i<topology.num_interfaces;i++) {
            if(interfaces[i].intf_type!=MEDIA_INTF_T_V4L_VIDEO) continue;
            dev_t d=makedev(interfaces[i].devnode.major,interfaces[i].devnode.minor);
            for(unsigned int j=0;j<n;j++) if(m2m[j]==d) {
                allow=1;
                printf("UEVENT /sys/dev/char/%u:%u/uevent\n",major(d),minor(d));
            }
        }
        printf("MEDIA %s allowed=%d\n",path,allow);
        free(interfaces);
    }
    closedir(dir);
    return 0;
}
