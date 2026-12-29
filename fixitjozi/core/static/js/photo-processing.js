"use strict";
/* Local-only preparation. Server validation remains authoritative. */
window.FixItPhotoProcessing = (() => {
  const limit=5*1024*1024, sourceLimit=20*1024*1024, edge=1600;
  const words=()=>document.getElementById('media-messages')?.dataset || {};
  const format=bytes=>new Intl.NumberFormat(document.documentElement.lang,{maximumFractionDigits:1}).format(bytes/1024)+' KB';
  async function decode(file) {
    if (typeof createImageBitmap==='function') {
      try { return await createImageBitmap(file,{imageOrientation:'from-image'}); } catch { /* Try the image decoder. */ }
    }
    return new Promise((resolve,reject)=>{
      const url=URL.createObjectURL(file), image=new Image();
      image.onload=()=>{URL.revokeObjectURL(url);resolve(image);};
      image.onerror=()=>{URL.revokeObjectURL(url);reject(new Error(words().invalidPhoto));}; image.src=url;
    });
  }
  async function prepare(file) {
    const copy=words();
    if (!['image/jpeg','image/png','image/webp'].includes(file.type)) throw new Error(copy.photoType);
    if (file.size>sourceLimit) throw new Error(copy.sourceLarge);
    let image;
    try {
      image=await decode(file);
      const width=image.width || image.naturalWidth, height=image.height || image.naturalHeight;
      if (!width || !height || width*height>48000000) throw new Error(copy.invalidPhoto);
      const ratio=Math.min(1,edge/Math.max(width,height));
      const canvas=document.createElement('canvas'); canvas.width=Math.max(1,Math.round(width*ratio)); canvas.height=Math.max(1,Math.round(height*ratio));
      const context=canvas.getContext('2d'); if (!context) throw new Error(copy.prepareFailed);
      context.fillStyle='#fff'; context.fillRect(0,0,canvas.width,canvas.height); context.drawImage(image,0,0,canvas.width,canvas.height);
      const blob=await new Promise((resolve,reject)=>canvas.toBlob(value=>value ? resolve(value) : reject(new Error(copy.prepareFailed)),'image/jpeg',.8));
      const result=blob.size<file.size ? new File([blob],file.name.replace(/\.[^.]+$/,'')+'.jpg',{type:'image/jpeg',lastModified:file.lastModified}) : file;
      if (result.size>limit) throw new Error(copy.photoSize);
      return {file:result,originalSize:file.size,preparedSize:result.size,optimized:result!==file};
    } catch(error) {
      if (file.size>limit) throw new Error(copy.photoSize);
      // Keep a valid-sized original if the browser cannot decode/encode it.
      // Corrupt or unsupported content will still be rejected by the server.
      return {file,originalSize:file.size,preparedSize:file.size,optimized:false,fallback:true};
    } finally { image?.close?.(); }
  }
  return {prepare,format,words};
})();
