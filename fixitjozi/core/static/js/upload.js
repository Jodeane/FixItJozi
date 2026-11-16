"use strict";
window.FixItUpload={send:(url,{headers={},body,onProgress}={})=>new Promise((resolve,reject)=>{
  const target=new URL(url,location.origin);
  if(target.origin!==location.origin){reject(new Error('Unexpected upload destination.'));return;}
  const request=new XMLHttpRequest(); request.open('POST',target.href);request.withCredentials=true;request.timeout=60000;
  Object.entries(headers).forEach(([name,value])=>request.setRequestHeader(name,value));
  request.upload.addEventListener('progress',event=>onProgress?.(event.lengthComputable ? Math.min(100,Math.round(event.loaded/event.total*100)) : null));
  request.upload.addEventListener('load',()=>onProgress?.(100));
  request.addEventListener('load',()=>resolve({status:request.status,ok:request.status>=200&&request.status<300,
    redirected:Boolean(request.responseURL && new URL(request.responseURL).pathname!==target.pathname),
    json:async()=>JSON.parse(request.responseText)}));
  request.addEventListener('error',()=>reject(new TypeError('Upload connection interrupted.')));
  request.addEventListener('timeout',()=>reject(new DOMException('Upload timed out.','TimeoutError')));
  request.addEventListener('abort',()=>reject(new DOMException('Upload interrupted.','AbortError')));
  request.send(body);
})};
