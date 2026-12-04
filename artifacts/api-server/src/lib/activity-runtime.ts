/** Hosted API process health is not the health of an external execution worker. */
export function activityRuntimeReady(runtime:{desired:boolean;state:string;expires_at:string|Date|null;updated_at:string|Date}|undefined,now=Date.now()):boolean {
 if(!runtime||runtime.desired!==true||runtime.state!=='active')return false;
 const updated=new Date(runtime.updated_at).getTime(),expires=runtime.expires_at===null?Infinity:new Date(runtime.expires_at).getTime();
 return Number.isFinite(updated)&&updated<=now+1000&&now-updated<30_000&&expires>now;
}
