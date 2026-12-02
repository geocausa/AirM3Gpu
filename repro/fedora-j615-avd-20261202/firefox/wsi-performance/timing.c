#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <errno.h>
#include <time.h>
#include <string.h>
#include <stdlib.h>
#include <poll.h>
#include <xf86drm.h>
#include "asahi_drm.h"
/* Client-local aggregate timings; no payload reads or frame-by-frame I/O. */
struct metric { const char *name; unsigned long req; _Atomic uint64_t calls,ns,max_ns,errors; };
static struct metric stats[] = {
 {"SUBMIT",DRM_IOCTL_ASAHI_SUBMIT,0,0,0,0},
 {"VM_BIND",DRM_IOCTL_ASAHI_VM_BIND,0,0,0,0},
 {"GEM_CREATE",DRM_IOCTL_ASAHI_GEM_CREATE,0,0,0,0},
 {"GEM_CLOSE",DRM_IOCTL_GEM_CLOSE,0,0,0,0},
 {"PRIME_IMPORT",DRM_IOCTL_PRIME_FD_TO_HANDLE,0,0,0,0},
 {"PRIME_EXPORT",DRM_IOCTL_PRIME_HANDLE_TO_FD,0,0,0,0},
 {"SYNC_WAIT",DRM_IOCTL_SYNCOBJ_WAIT,0,0,0,0},
 {"TIMELINE_WAIT",DRM_IOCTL_SYNCOBJ_TIMELINE_WAIT,0,0,0,0},
 {"SYNC_TRANSFER",DRM_IOCTL_SYNCOBJ_TRANSFER,0,0,0,0},
 {"SYNC_SIGNAL",DRM_IOCTL_SYNCOBJ_SIGNAL,0,0,0,0},
 {"TIMELINE_SIGNAL",DRM_IOCTL_SYNCOBJ_TIMELINE_SIGNAL,0,0,0,0},
 {"OTHER_DRM",0,0,0,0,0}
};
static struct metric poll_stats={.name="POLL"},ppoll_stats={.name="PPOLL"};
static int (*real_drm)(int,unsigned long,void*);
static int (*real_poll)(struct pollfd*,nfds_t,int);
static int (*real_ppoll)(struct pollfd*,nfds_t,const struct timespec*,const sigset_t*);
static pthread_once_t once=PTHREAD_ONCE_INIT;
static int enabled;
static uint64_t now(void){struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000ull+t.tv_nsec;}
static void init(void){
 real_drm=(int(*)(int,unsigned long,void*))dlsym(RTLD_NEXT,"drmIoctl");
 real_poll=(int(*)(struct pollfd*,nfds_t,int))dlsym(RTLD_NEXT,"poll");
 real_ppoll=(int(*)(struct pollfd*,nfds_t,const struct timespec*,const sigset_t*))dlsym(RTLD_NEXT,"ppoll");
 enabled=!strcmp(program_invocation_short_name,"glmark2-wayland")||!strcmp(program_invocation_short_name,"forward-test");
}
static void add(struct metric *m,uint64_t ns,int failed){
 atomic_fetch_add_explicit(&m->calls,1,memory_order_relaxed);
 atomic_fetch_add_explicit(&m->ns,ns,memory_order_relaxed);
 if(failed)atomic_fetch_add_explicit(&m->errors,1,memory_order_relaxed);
 uint64_t old=atomic_load_explicit(&m->max_ns,memory_order_relaxed);
 while(ns>old&&!atomic_compare_exchange_weak_explicit(&m->max_ns,&old,ns,memory_order_relaxed,memory_order_relaxed)){}
}
int drmIoctl(int fd,unsigned long req,void *arg){
 int e=errno;pthread_once(&once,init);errno=e;
 if(!real_drm){errno=ENOSYS;return -1;}
 if(!enabled)return real_drm(fd,req,arg);
 uint64_t t=now();errno=e;int r=real_drm(fd,req,arg),saved=errno;
 struct metric *m=&stats[sizeof(stats)/sizeof(stats[0])-1];
 for(size_t i=0;i<sizeof(stats)/sizeof(stats[0])-1;i++)if(stats[i].req==req){m=&stats[i];break;}
 add(m,now()-t,r!=0);errno=saved;return r;
}
int poll(struct pollfd *fds,nfds_t n,int timeout){
 int e=errno;pthread_once(&once,init);errno=e;
 if(!real_poll){errno=ENOSYS;return -1;}
 if(!enabled)return real_poll(fds,n,timeout);
 uint64_t t=now();errno=e;int r=real_poll(fds,n,timeout),saved=errno;add(&poll_stats,now()-t,r<0);errno=saved;return r;
}
int ppoll(struct pollfd *fds,nfds_t n,const struct timespec *timeout,const sigset_t *mask){
 int e=errno;pthread_once(&once,init);errno=e;
 if(!real_ppoll){errno=ENOSYS;return -1;}
 if(!enabled)return real_ppoll(fds,n,timeout,mask);
 uint64_t t=now();errno=e;int r=real_ppoll(fds,n,timeout,mask),saved=errno;add(&ppoll_stats,now()-t,r<0);errno=saved;return r;
}
static void print(struct metric *m){
 uint64_t n=atomic_load(&m->calls);if(n)fprintf(stderr,"PROFILE %s %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",m->name,n,atomic_load(&m->ns),atomic_load(&m->max_ns),atomic_load(&m->errors));
}
__attribute__((destructor)) static void report(void){if(!enabled)return;for(size_t i=0;i<sizeof(stats)/sizeof(stats[0]);i++)print(&stats[i]);print(&poll_stats);print(&ppoll_stats);}
