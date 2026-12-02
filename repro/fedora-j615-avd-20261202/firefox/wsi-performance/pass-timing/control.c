#define _POSIX_C_SOURCE 200809L
#define GL_GLEXT_PROTOTYPES
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GL/gl.h>
#include <GL/glext.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include <time.h>
enum {N=4,WARM=16,RUN=120};
static int w,h;
static GLuint fbo[N],tex[N],prog[N],vao;
static const int weights[9]={1,8,28,56,70,56,28,8,1};
static const char *vs="#version 330 core\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.0-1.0,0,1);}";
static const char *base="#version 330 core\nout vec4 c;void main(){ivec2 p=ivec2(gl_FragCoord.xy);float x=float(((p.x/16)^(p.y/16))&1);c=vec4(x,x,x,1);}";
static const char *blur="#version 330 core\nuniform sampler2D src;uniform ivec2 axis;out vec4 c;void main(){ivec2 p=ivec2(gl_FragCoord.xy),s=textureSize(src,0)-1;int k[9]=int[9](1,8,28,56,70,56,28,8,1);vec4 a=vec4(0);for(int i=0;i<9;i++)a+=float(k[i])*texelFetch(src,clamp(p+(i-4)*axis,ivec2(0),s),0);c=a/256.0;}";
static const char *composite="#version 330 core\nuniform sampler2D src;uniform sampler2D original;out vec4 c;void main(){ivec2 p=ivec2(gl_FragCoord.xy);c=(texelFetch(src,p,0)+texelFetch(original,p,0))*0.5;}";
static GLuint shader(GLenum type,const char*s){GLuint a=glCreateShader(type);glShaderSource(a,1,&s,NULL);glCompileShader(a);GLint ok;glGetShaderiv(a,GL_COMPILE_STATUS,&ok);if(!ok){char log[4096];glGetShaderInfoLog(a,sizeof(log),NULL,log);fprintf(stderr,"%s\n",log);exit(3);}return a;}
static GLuint program(const char*s){GLuint a=glCreateProgram(),v=shader(GL_VERTEX_SHADER,vs),f=shader(GL_FRAGMENT_SHADER,s);glAttachShader(a,v);glAttachShader(a,f);glLinkProgram(a);GLint ok;glGetProgramiv(a,GL_LINK_STATUS,&ok);assert(ok);glDeleteShader(v);glDeleteShader(f);return a;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void pass(int p){
 glBindFramebuffer(GL_FRAMEBUFFER,fbo[p]);glViewport(0,0,w,h);glUseProgram(prog[p]);
 if(p){glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,tex[p-1]);glUniform1i(glGetUniformLocation(prog[p],"src"),0);}
 if(p==1||p==2)glUniform2i(glGetUniformLocation(prog[p],"axis"),p==1,p==2);
 if(p==3){glActiveTexture(GL_TEXTURE1);glBindTexture(GL_TEXTURE_2D,tex[0]);glUniform1i(glGetUniformLocation(prog[p],"original"),1);}
 glDrawArrays(GL_TRIANGLES,0,3);
}
static int clamp(int p,int s){return p<0?0:p>=s?s-1:p;}
static void check(void){
 size_t n=(size_t)w*h;uint8_t *a=malloc(n),*b=malloc(n),*c=malloc(n),*out=malloc(n*4);assert(a&&b&&c&&out);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)a[(size_t)y*w+x]=((x/16)^(y/16))&1?255:0;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){int sum=0;for(int j=0;j<9;j++)sum+=weights[j]*a[(size_t)y*w+clamp(x+j-4,w)];b[(size_t)y*w+x]=(sum+128)/256;}
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){int sum=0;for(int j=0;j<9;j++)sum+=weights[j]*b[(size_t)clamp(y+j-4,h)*w+x];c[(size_t)y*w+x]=(sum+128)/256;}
 for(int p=0;p<N;p++){
  glBindFramebuffer(GL_FRAMEBUFFER,fbo[p]);glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,out);
  unsigned bad=0,max=0;uint64_t hash=14695981039346656037ull;
  for(size_t i=0;i<n;i++){int expected=p==0?a[i]:p==1?b[i]:p==2?c[i]:(a[i]+c[i]+1)/2;
   for(int j=0;j<4;j++){unsigned err=abs((int)out[i*4+j]-(j==3?255:expected));if(err>max)max=err;if(err>(p==0?0:2))bad++;hash=(hash^out[i*4+j])*1099511628211ull;}}
  printf("CHECK %d pixels=%zu max_error=%u bad_channels=%u fnv=%016llx\n",p,n,max,bad,(unsigned long long)hash);assert(!bad);
 }
 free(a);free(b);free(c);free(out);
}
int main(int argc,char**argv){
 assert(argc==4);int mode=atoi(argv[3]);assert(mode>=0&&mode<=2);w=atoi(argv[1]);h=atoi(argv[2]);assert(w>0&&w<=4096&&h>0&&h<=2160);
 EGLDisplay d=eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA,EGL_DEFAULT_DISPLAY,NULL);assert(d!=EGL_NO_DISPLAY&&eglInitialize(d,NULL,NULL)&&eglBindAPI(EGL_OPENGL_API));
 EGLint cfg[]={EGL_RENDERABLE_TYPE,EGL_OPENGL_BIT,EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_NONE};EGLConfig ec;EGLint n;assert(eglChooseConfig(d,cfg,&ec,1,&n)&&n);
 EGLint ctx[]={EGL_CONTEXT_MAJOR_VERSION,3,EGL_CONTEXT_MINOR_VERSION,3,EGL_CONTEXT_OPENGL_PROFILE_MASK,EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT,EGL_NONE};
 EGLContext e=eglCreateContext(d,ec,EGL_NO_CONTEXT,ctx);assert(e!=EGL_NO_CONTEXT&&eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,e));
 printf("RENDERER %s\nVERSION %s\nSIZE %d %d\n",glGetString(GL_RENDERER),glGetString(GL_VERSION),w,h);
 GLint bits=0;glGetQueryiv(GL_TIMESTAMP,GL_QUERY_COUNTER_BITS,&bits);printf("TIMESTAMP_BITS %d\n",bits);assert(bits>=32);
 glGenVertexArrays(1,&vao);glBindVertexArray(vao);glDisable(GL_DITHER);glDisable(GL_BLEND);glGenTextures(N,tex);glGenFramebuffers(N,fbo);
 for(int p=0;p<N;p++){glBindTexture(GL_TEXTURE_2D,tex[p]);glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);glBindFramebuffer(GL_FRAMEBUFFER,fbo[p]);glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex[p],0);assert(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE);}
 prog[0]=program(base);prog[1]=program(blur);prog[2]=prog[1];prog[3]=program(composite);
 for(int i=0;i<WARM;i++)for(int p=0;p<N;p++)pass(p);
 glFinish();assert(!glGetError());
 GLuint q[RUN][N+1];glGenQueries(RUN*(N+1),&q[0][0]);double t=now();
 if(mode==1)glQueryCounter(q[0][0],GL_TIMESTAMP);
 for(int i=0;i<RUN;i++){if(mode==2)glQueryCounter(q[i][0],GL_TIMESTAMP);for(int p=0;p<N;p++){pass(p);if(mode==2)glQueryCounter(q[i][p+1],GL_TIMESTAMP);}}
 if(mode==1)glQueryCounter(q[RUN-1][N],GL_TIMESTAMP);
 glFinish();printf("MODE %d FRAMES %d WALL_MS %.3f\n",mode,RUN,1000*(now()-t));assert(!glGetError());
 if(mode==1){GLuint64 a,b;glGetQueryObjectui64v(q[0][0],GL_QUERY_RESULT,&a);glGetQueryObjectui64v(q[RUN-1][N],GL_QUERY_RESULT,&b);assert(b>a);printf("BATCH_GPU_NS %llu\n",(unsigned long long)(b-a));}
 if(mode==2)for(int i=0;i<RUN;i++){GLuint64 a[N+1];for(int p=0;p<=N;p++)glGetQueryObjectui64v(q[i][p],GL_QUERY_RESULT,&a[p]);
  printf("FRAME %d",i);for(int p=0;p<N;p++){assert(a[p+1]>=a[p]);printf(" %llu",(unsigned long long)(a[p+1]-a[p]));}puts("");}
 check();assert(!glGetError());glDeleteQueries(RUN*(N+1),&q[0][0]);glDeleteFramebuffers(N,fbo);glDeleteTextures(N,tex);glDeleteProgram(prog[0]);glDeleteProgram(prog[1]);glDeleteProgram(prog[3]);glDeleteVertexArrays(1,&vao);
 eglMakeCurrent(d,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);eglDestroyContext(d,e);eglTerminate(d);puts("PASS");return 0;
}
