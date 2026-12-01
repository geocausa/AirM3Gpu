#include <vulkan/vulkan.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define V(x) do { VkResult r=(x); if(r!=VK_SUCCESS){fprintf(stderr,"%s: %d\n",#x,r);return 2;} } while(0)
static uint32_t type(VkPhysicalDevice p,uint32_t bits,uint32_t flags){
 VkPhysicalDeviceMemoryProperties m;vkGetPhysicalDeviceMemoryProperties(p,&m);
 for(uint32_t i=0;i<m.memoryTypeCount;i++)if((bits&(1u<<i))&&(m.memoryTypes[i].propertyFlags&flags)==flags)return i;
 exit(3);
}
int main(void){
 VkApplicationInfo ai={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_2};
 VkInstanceCreateInfo ii={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai};
 VkInstance inst;V(vkCreateInstance(&ii,0,&inst));uint32_t n=0;V(vkEnumeratePhysicalDevices(inst,&n,0));if(n!=1)return 4;
 VkPhysicalDevice p;V(vkEnumeratePhysicalDevices(inst,&n,&p));VkPhysicalDeviceProperties pp;vkGetPhysicalDeviceProperties(p,&pp);
 if(!strstr(pp.deviceName,"Apple M3")||pp.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU)return 4;
 uint32_t qn=0;vkGetPhysicalDeviceQueueFamilyProperties(p,&qn,0);VkQueueFamilyProperties *qp=calloc(qn,sizeof(*qp));vkGetPhysicalDeviceQueueFamilyProperties(p,&qn,qp);uint32_t qf=0;while(qf<qn&&!(qp[qf].queueFlags&VK_QUEUE_GRAPHICS_BIT))qf++;free(qp);if(qf==qn)return 4;
 float pr=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=qf,.queueCount=1,.pQueuePriorities=&pr};
 VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi};
 VkDevice d;V(vkCreateDevice(p,&di,0,&d));VkQueue q;vkGetDeviceQueue(d,qf,0,&q);
 VkImageCreateInfo im={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.format=VK_FORMAT_R8G8B8A8_UNORM,.extent={16,16,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED};
 VkImage image;V(vkCreateImage(d,&im,0,&image));VkMemoryRequirements req;vkGetImageMemoryRequirements(d,image,&req);
 VkMemoryAllocateInfo ma={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=type(p,req.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)};
 VkDeviceMemory mem;V(vkAllocateMemory(d,&ma,0,&mem));V(vkBindImageMemory(d,image,mem,0));
 VkImageViewCreateInfo vi={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=image,.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=im.format,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};
 VkImageView view;V(vkCreateImageView(d,&vi,0,&view));
 VkAttachmentDescription ad={.format=im.format,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL};
 VkAttachmentReference ar={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
 VkSubpassDescription sd={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&ar};
 VkSubpassDependency dep={.srcSubpass=0,.dstSubpass=VK_SUBPASS_EXTERNAL,.srcStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,.dstStageMask=VK_PIPELINE_STAGE_TRANSFER_BIT,.srcAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT};
 VkRenderPassCreateInfo ri={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,.attachmentCount=1,.pAttachments=&ad,.subpassCount=1,.pSubpasses=&sd,.dependencyCount=1,.pDependencies=&dep};
 VkRenderPass rp;V(vkCreateRenderPass(d,&ri,0,&rp));
 VkFramebufferCreateInfo fi={.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=rp,.attachmentCount=1,.pAttachments=&view,.width=16,.height=16,.layers=1};
 VkFramebuffer fb;V(vkCreateFramebuffer(d,&fi,0,&fb));
 VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=1024,.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};
 VkBuffer buf;V(vkCreateBuffer(d,&bi,0,&buf));vkGetBufferMemoryRequirements(d,buf,&req);ma.allocationSize=req.size;ma.memoryTypeIndex=type(p,req.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
 VkDeviceMemory bm;V(vkAllocateMemory(d,&ma,0,&bm));V(vkBindBufferMemory(d,buf,bm,0));
 uint8_t *out;V(vkMapMemory(d,bm,0,1024,0,(void**)&out));memset(out,0x55,1024);
 VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=qf};VkCommandPool pool;V(vkCreateCommandPool(d,&pi,0,&pool));
 VkCommandBufferAllocateInfo ci={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};VkCommandBuffer cb;V(vkAllocateCommandBuffers(d,&ci,&cb));
 VkCommandBufferBeginInfo cbi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};V(vkBeginCommandBuffer(cb,&cbi));
 VkClearValue clear={.color.float32={0,1,0,1}};VkRenderPassBeginInfo rb={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=rp,.framebuffer=fb,.renderArea={{0,0},{16,16}},.clearValueCount=1,.pClearValues=&clear};
 vkCmdBeginRenderPass(cb,&rb,VK_SUBPASS_CONTENTS_INLINE);vkCmdEndRenderPass(cb);
 VkBufferImageCopy reg={.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={16,16,1}};
 vkCmdCopyImageToBuffer(cb,image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buf,1,&reg);
 VkMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
 vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,0,0,0);
 V(vkEndCommandBuffer(cb));VkFenceCreateInfo fci={.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VkFence f;V(vkCreateFence(d,&fci,0,&f));
 VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cb};V(vkQueueSubmit(q,1,&si,f));V(vkWaitForFences(d,1,&f,VK_TRUE,5000000000ULL));
 unsigned wrong=0;for(unsigned i=0;i<256;i++)if(out[4*i]!=0||out[4*i+1]!=255||out[4*i+2]!=0||out[4*i+3]!=255)wrong++;
 printf("device=%s render_clear_pixels=256 wrong=%u\n",pp.deviceName,wrong);
 vkUnmapMemory(d,bm);vkDestroyFence(d,f,0);vkDestroyCommandPool(d,pool,0);vkDestroyBuffer(d,buf,0);vkFreeMemory(d,bm,0);vkDestroyFramebuffer(d,fb,0);vkDestroyRenderPass(d,rp,0);vkDestroyImageView(d,view,0);vkDestroyImage(d,image,0);vkFreeMemory(d,mem,0);vkDestroyDevice(d,0);vkDestroyInstance(inst,0);return wrong?3:0;
}
