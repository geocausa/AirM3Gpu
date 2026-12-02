#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>

static const char *shader_source = R"MSL(
#include <metal_stdlib>
using namespace metal;
struct V { float4 position [[position]]; };
vertex V vert(uint i [[vertex_id]]) {
 float2 p=float2((i<<1)&2,i&2);
 return V{float4(p*2.0-1.0,0,1)};
}
fragment float4 base(V in [[stage_in]]) {
 uint2 p=uint2(in.position.xy);
 float x=float(((p.x/16)^(p.y/16))&1);
 return float4(x,x,x,1);
}
fragment float4 blur(V in [[stage_in]],texture2d<float,access::read> src [[texture(0)]],constant int2 &axis [[buffer(0)]]) {
 int2 p=int2(in.position.xy),s=int2(src.get_width(),src.get_height())-1;
 const int k[9]={1,8,28,56,70,56,28,8,1};
 float4 a=0;
 for(int i=0;i<9;i++) a+=float(k[i])*src.read(uint2(clamp(p+(i-4)*axis,int2(0),s)));
 return a/256.0;
}
fragment float4 composite(V in [[stage_in]],texture2d<float,access::read> src [[texture(0)]],texture2d<float,access::read> original [[texture(1)]]) {
 uint2 p=uint2(in.position.xy);
 return (src.read(p)+original.read(p))*0.5;
}
)MSL";
static void require(bool b,const char *why) { if(!b){fprintf(stderr,"FAIL: %s\n",why);exit(1);} }
static void wait_ok(id<MTLCommandBuffer> b) {
 [b commit];[b waitUntilCompleted];
 if(b.status!=MTLCommandBufferStatusCompleted){fprintf(stderr,"Metal command failed: %s\n",b.error.localizedDescription.UTF8String);exit(2);}
}
static double now_ms(){using namespace std::chrono;return duration<double,std::milli>(steady_clock::now().time_since_epoch()).count();}
static int clampi(int p,int n){return std::max(0,std::min(p,n-1));}

int main(int argc,char **argv){ @autoreleasepool {
 require(argc==3,"usage: metal-pass-timing WIDTH HEIGHT");
 const int w=atoi(argv[1]),h=atoi(argv[2]);
 require(w>0&&w<=4096&&h>0&&h<=2160,"invalid size");
 constexpr int N=4,WARM=16,RUN=120;
 id<MTLDevice> device=MTLCreateSystemDefaultDevice();
 require(device!=nil,"Metal device");
 printf("RENDERER %s\nSIZE %d %d\n",device.name.UTF8String,w,h);
 NSError *error=nil;
 MTLCompileOptions *opts=[MTLCompileOptions new];
 opts.fastMathEnabled=NO;
 id<MTLLibrary> lib=[device newLibraryWithSource:[NSString stringWithUTF8String:shader_source] options:opts error:&error];
 if(!lib){fprintf(stderr,"%s\n",error.localizedDescription.UTF8String);return 2;}
 id<MTLRenderPipelineState> pipes[N];
 id<MTLTexture> textures[N];
 NSArray<NSString *> *names=@[@"base",@"blur",@"blur",@"composite"];
 for(int p=0;p<N;p++){
  MTLRenderPipelineDescriptor *d=[MTLRenderPipelineDescriptor new];
  d.vertexFunction=[lib newFunctionWithName:@"vert"];
  d.fragmentFunction=[lib newFunctionWithName:names[p]];
  d.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
  pipes[p]=[device newRenderPipelineStateWithDescriptor:d error:&error];
  if(!pipes[p]){fprintf(stderr,"%s\n",error.localizedDescription.UTF8String);return 2;}
  MTLTextureDescriptor *t=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:NO];
  t.storageMode=MTLStorageModePrivate;
  t.usage=MTLTextureUsageRenderTarget|MTLTextureUsageShaderRead;
  textures[p]=[device newTextureWithDescriptor:t];
  require(textures[p]!=nil,"texture allocation");
 }
 id<MTLCommandQueue> queue=[device newCommandQueue];require(queue!=nil,"command queue");
 auto encode=[&](id<MTLCommandBuffer> b,int frames) {
  for(int i=0;i<frames;i++)for(int p=0;p<N;p++){@autoreleasepool{
   MTLRenderPassDescriptor *r=[MTLRenderPassDescriptor renderPassDescriptor];
   r.colorAttachments[0].texture=textures[p];
   r.colorAttachments[0].loadAction=MTLLoadActionDontCare;
   r.colorAttachments[0].storeAction=MTLStoreActionStore;
   id<MTLRenderCommandEncoder> e=[b renderCommandEncoderWithDescriptor:r];
   require(e!=nil,"render encoder");
   [e setRenderPipelineState:pipes[p]];
   if(p)[e setFragmentTexture:textures[p-1] atIndex:0];
   if(p==1||p==2){int32_t axis[2]={p==1,p==2};[e setFragmentBytes:axis length:sizeof(axis) atIndex:0];}
   if(p==3)[e setFragmentTexture:textures[0] atIndex:1];
   [e drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
   [e endEncoding];
  }}
 };
 id<MTLCommandBuffer> warm=[queue commandBuffer];require(warm!=nil,"warmup command buffer");encode(warm,WARM);wait_ok(warm);
 const double t=now_ms();
 id<MTLCommandBuffer> batch=[queue commandBuffer];require(batch!=nil,"batch command buffer");encode(batch,RUN);wait_ok(batch);
 const double wall=now_ms()-t;
 const double gpu=(batch.GPUEndTime-batch.GPUStartTime)*1000.0;
 require(gpu>0&&std::isfinite(gpu),"GPU timestamps unavailable");
 printf("FRAMES %d WALL_MS %.6f BATCH_GPU_MS %.6f\n",RUN,wall,gpu);
 // Readback is intentionally outside the timed batch.
 const size_t n=(size_t)w*h,row=((size_t)w*4+255)&~size_t(255);
 const int k[9]={1,8,28,56,70,56,28,8,1};
 std::vector<uint8_t> a(n),b(n),c(n);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)a[(size_t)y*w+x]=((x/16)^(y/16))&1?255:0;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){int sum=0;for(int j=0;j<9;j++)sum+=k[j]*a[(size_t)y*w+clampi(x+j-4,w)];b[(size_t)y*w+x]=(sum+128)/256;}
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){int sum=0;for(int j=0;j<9;j++)sum+=k[j]*b[(size_t)clampi(y+j-4,h)*w+x];c[(size_t)y*w+x]=(sum+128)/256;}
 for(int p=0;p<N;p++){
  id<MTLBuffer> read=[device newBufferWithLength:row*h options:MTLResourceStorageModeShared];require(read!=nil,"readback allocation");
  id<MTLCommandBuffer> cb=[queue commandBuffer];id<MTLBlitCommandEncoder> blit=[cb blitCommandEncoder];
  [blit copyFromTexture:textures[p] sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0) sourceSize:MTLSizeMake(w,h,1) toBuffer:read destinationOffset:0 destinationBytesPerRow:row destinationBytesPerImage:row*h];[blit endEncoding];wait_ok(cb);
  const uint8_t *data=(const uint8_t*)read.contents;unsigned maxerr=0,bad=0;uint64_t hash=14695981039346656037ull;
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){
   size_t i=(size_t)y*w+x;int expected=p==0?a[i]:p==1?b[i]:p==2?c[i]:(a[i]+c[i]+1)/2;
   for(int j=0;j<4;j++){uint8_t v=data[(size_t)y*row+x*4+j];unsigned err=abs((int)v-(j==3?255:expected));maxerr=std::max(maxerr,err);if(err>(p==0?0:2))bad++;hash=(hash^v)*1099511628211ull;}
  }
  printf("CHECK %d pixels=%zu max_error=%u bad_channels=%u fnv=%016llx\n",p,n,maxerr,bad,(unsigned long long)hash);
  require(bad==0,"pixel reference mismatch");
 }
 puts("PASS");return 0;
}}
