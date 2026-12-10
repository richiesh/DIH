/* 原创背景音乐：五声音阶（D宫）古琴风格循环，Karplus-Strong 拨弦合成。代码生成，作者原创，CC0，可自由使用。 */
function xiakeBGM(sr){
 const beat=60/63,bar=beat*4,bars=16,len=Math.round(sr*bar*bars),out=new Float32Array(len);
 let seed=20130519;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
 const S=[0,2,4,7,9],f=(d,o)=>293.66*Math.pow(2,o+(S[((d%5)+5)%5]+12*Math.floor(d/5))/12);
 const pluck=(t,fr,amp,dec,bright)=>{const N=Math.max(2,Math.round(sr/fr)),b=new Float32Array(N);let p=0;
  for(let i=0;i<N;i++){p=p*(1-bright)+(rnd()*2-1)*bright;b[i]=p}
  const st=Math.round(t*sr),du=Math.round(dec*sr);
  for(let n=0;n<du;n++){const i=n%N,v=b[i];b[i]=0.4995*(v+b[(i+1)%N]);out[(st+n)%len]+=amp*v*(n<60?n/60:1)*Math.pow(0.001,n/du)}};
 const harm=(t,fr,amp,dec)=>{const st=Math.round(t*sr),du=Math.round(dec*sr);for(let n=0;n<du;n++){const e=Math.exp(-5*n/du)*(n<200?n/200:1);out[(st+n)%len]+=amp*e*Math.sin(2*Math.PI*fr*n/sr)}};
 // 旋律：[小节(1起), 拍(1起), 音级, 时值(拍)]；音级 0=D4，负数为低音区
 const M=[[1,1,3,2],[1,3,4,1],[1,4,5,1],[2,1,4,1.5],[2,2.5,3,.5],[2,3,2,2],[3,1,1,1],[3,2,2,1],[3,3,3,2],[4,1,0,4],
  [5,1,2,.5],[5,1.5,3,.5],[5,2,4,1],[5,3,5,2],[6,1,6,2],[6,3,5,1],[6,4,4,1],[7,1,3,1],[7,2,4,.5],[7,2.5,3,.5],[7,3,2,2],[8,1,1,2],[8,3,2,1],[8,4,1,1],
  [9,1,-2,1],[9,2,0,1],[9,3,1,1],[9,4,2,1],[10,1,3,3],[10,4,4,1],[11,1,5,1.5],[11,2.5,4,.5],[11,3,3,1],[11,4,2,1],[12,1,3,4],
  [13,1,4,1],[13,2,3,.5],[13,2.5,2,.5],[13,3,1,2],[14,1,2,1],[14,2,1,1],[14,3,0,2],[15,1,1,1],[15,2,-2,1],[15,3,-1,1],[15,4,0,1],[16,1,0,4]];
 for(const [b,bt,d,du] of M){const t=(b-1)*bar+(bt-1)*beat+(rnd()-.5)*0.03;pluck(t,f(d,0),.55,Math.max(1.6,du*beat*1.6),.55);
  if(du>=4)harm(t+beat*1.5,f(d,2),.10,3.2)}
 const BS=[0,0,-2,0,-1,-1,-2,-2,0,0,-1,-2,-1,0,-2,0];
 BS.forEach((d,i)=>{pluck(i*bar,f(d,-1),.3,bar*1.3,.35);pluck(i*bar+beat*2,f(d+2,-1),.16,bar*.9,.3)});
 // 简单混响：两路反馈延迟（循环拼接无缝）
 for(const [dl,g] of [[.31,.32],[.47,.24]]){const D=Math.round(dl*sr);for(let r=0;r<2;r++)for(let n=0;n<len;n++)out[n]+=g*out[(n-D+len)%len]*(r?0.5:1)}
 let m=0;for(let n=0;n<len;n++)m=Math.max(m,Math.abs(out[n]));for(let n=0;n<len;n++)out[n]*=0.8/m;return out}
if(typeof module!=='undefined')module.exports=xiakeBGM;
