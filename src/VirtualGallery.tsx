import {useEffect,useRef,useState,type ReactNode} from 'react';
export function visibleRows(count:number,columns:number,height:number,top:number,viewport:number){const rows=Math.ceil(count/columns);return [Math.max(0,Math.min(rows,Math.floor(top/height)-2)),Math.max(0,Math.min(rows,Math.ceil((top+viewport)/height)+2))] as const}
export function VirtualGallery<T>({items,density,resetKey,render}:{items:T[];density:number;resetKey:string;render:(item:T,index:number)=>ReactNode}){
 const ref=useRef<HTMLDivElement>(null);const [width,setWidth]=useState(0),[top,setTop]=useState(0),[viewport,setViewport]=useState(650);
 useEffect(()=>{const el=ref.current;if(!el)return;const resize=()=>{setWidth(el.clientWidth);setViewport(el.clientHeight)};resize();const observer=new ResizeObserver(resize);observer.observe(el);return()=>observer.disconnect()},[]);
 useEffect(()=>{if(ref.current)ref.current.scrollTop=0;setTop(0)},[resetKey,density]);
 const columns=Math.max(1,Math.floor((width+12)/(density+12))),height=width/columns<195?390:width/columns<245?350:330;
 const [first,last]=visibleRows(items.length,columns,height,top,viewport);
 return <div ref={ref} onScroll={e=>setTop(e.currentTarget.scrollTop)} style={{flex:1,minWidth:0,height:'max(360px,calc(100vh - 290px))',overflowY:'auto',overflowAnchor:'none'}} aria-label="Virtualized model gallery"><div style={{height:Math.ceil(items.length/columns)*height,position:'relative'}}>{Array.from({length:Math.max(0,last-first)},(_,i)=>{const row=first+i;return <div key={row} style={{position:'absolute',top:row*height,left:0,right:0,height:height-12,display:'grid',gridTemplateColumns:'repeat('+columns+',minmax(0,1fr))',gap:12,alignItems:'start'}}>{items.slice(row*columns,(row+1)*columns).map((item,j)=><div key={row*columns+j} style={{minWidth:0,maxHeight:height-12,overflow:'hidden'}}>{render(item,row*columns+j)}</div>)}</div>})}</div></div>
}
