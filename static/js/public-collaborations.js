document.querySelectorAll('.public-collaboration-avatar img').forEach(image=>{
  const useFallback=()=>image.remove();
  image.addEventListener('error',useFallback,{once:true});
  if(image.complete&&!image.naturalWidth)useFallback();
});
