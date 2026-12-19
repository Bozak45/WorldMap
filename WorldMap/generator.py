"""WorldMap • Minecraft Java 1.21.1. Lecture seule des régions."""
import io, os, re, time, sqlite3, zlib, struct, zipfile, sys, concurrent.futures as cf
from pathlib import Path
from functools import lru_cache
import numpy as np
import nbtlib
import zstandard as zs
import horizons

I=struct.Struct('>I').pack
def utf(s):
    b=s.encode()
    return len(b).to_bytes(2,'big')+b
@lru_cache(None)
def var(v):
    return bytes([v]) if v<128 else bytes([128+v%128])+var(v>>7)
def indices(t,b,n):
    if len(t['palette'])==1:return np.zeros(n,dtype='i4')
    b=max(b,(len(t['palette'])-1).bit_length())
    l=64//b
    return ((np.asarray(t['data'],dtype=np.uint64)[:,None] >> (np.arange(l,dtype=np.uint64)*b))&((1<<b)-1)).ravel()[:n].astype('i4')

AIR=('minecraft:air',())
def chunk(raw,cx,cz):
    root=nbtlib.File.parse(io.BytesIO(raw))
    if (root['xPos'],root['zPos'])!=(cx,cz):raise ValueError(f'Coordonnées incohérentes {cx},{cz}')
    sections=[s for s in root['sections'] if 'block_states' in s]
    if not sections:raise ValueError('Section sans block_states')
    low=int(root['yPos'])*16
    high=(max(int(s['Y']) for s in sections)+1)*16
    if not 16<=high-low<=4094:raise ValueError('Hauteur non prise en charge')
    states={AIR:0}
    layers={}
    for s in sections:
        t=s['block_states']
        keys=[]
        for p in t['palette']:
            name=str(p['Name'])
            key=AIR if name in ('minecraft:air','minecraft:cave_air','minecraft:void_air') else (name,tuple(sorted((str(k),str(v)) for k,v in p.get('Properties',{}).items())))
            keys.append(states.setdefault(key,len(states)))
        if any(keys):layers[int(s['Y'])*16-low]=(t,keys)
    height=max(layers,default=0)+16
    blocks=np.zeros((height,256),dtype='i4')
    for y,(t,keys) in layers.items():
        blocks[y:y+16]=keys[0] if len(keys)==1 else np.array(keys)[indices(t,4,4096)].reshape(16,256)
    names=list(states)
    visible=np.array([i!=0 and s[0].split(':')[-1] not in ('short_grass','tall_grass','large_fern','seagrass','tall_seagrass','kelp','kelp_plant','light') for i,s in enumerate(names)])
    water=np.array([s[0]=='minecraft:water' for s in names])
    def top(mask):
        a=mask[blocks[::-1]]
        return np.where(a.any(axis=0),height-1-a.argmax(axis=0),-1)
    surface=top(visible)
    ground=top(visible&~water)
    ground=np.where(ground<0,surface,ground)
    biomes=['minecraft:plains']*256
    for s in sections:
        y=int(s['Y'])*16-low
        ids=np.where((surface>=y)&(surface<y+16))[0]
        if len(ids) and 'biomes' in s:
            t=s['biomes']; pi=indices(t,1,64)
            for i in ids:biomes[i]=str(t['palette'][int(pi[(surface[i]-y)//4*16+i//64*4+(i%16)//4])])
    # Nibbles in Anvil are ordered Y,Z,X. Capture any existing light from
    # torches, lanterns etc. at the block immediately above each interval.
    lamps={}
    for s in root['sections']:
        a=s.get('BlockLight')
        if a is not None and len(a)==2048:
            packed=np.asarray(a,dtype='u1')
            vals=np.empty(4096,dtype='u1')
            vals[::2]=packed&15;vals[1::2]=packed>>4
            lamps[int(s['Y'])-low//16]=vals
    # Runs of identical blocks, ordered top to bottom for each x,z column
    cols,ys=np.nonzero(blocks[1:].T!=blocks[:-1].T)
    changes=[[] for _ in range(256)]
    for i,y in zip(cols.tolist(),ys.tolist()):changes[i].append(y+1)
    result=[]
    for x in range(16):
        for z in range(16):
            i=z*16+x
            g=int(ground[i]);h=int(surface[i])
            runs=[];last=0
            for y in changes[i]+[height]:
                lum=0
                if lamps:
                    lightsection=lamps.get(y//16)
                    if lightsection is not None:lum=int(lightsection[(y%16)*256+i])
                runs.append((names[blocks[last,i]],y-last,lum))
                last=y
            if runs[-1][0]==AIR:runs[-1]=(AIR,runs[-1][1]+high-low+1-height,0)
            else:runs.append((AIR,high-low+1-height,0))
            result.append((biomes[i],names[blocks[g,i]] if g>=0 else AIR,g+low,h+low,runs[::-1]))
    return result

@lru_cache(None)
def nbt(key):
    name,props=key
    b=b'\x0a\0\0'
    if props:b+=b'\x0a'+utf('Properties')+b''.join(b'\x08'+utf(k)+utf(v) for k,v in props)+b'\0'
    return b+b'\x08'+utf('Name')+utf(name)+b'\0'
def xaero(groups):
    data=bytearray(b'\xff\0\x06\0\x08')
    states={};biomes={}
    for (a,b),tiles in groups.items():
        data.append(a*16+b)
        for x in range(4):
            for z in range(4):
                if (x,z) not in tiles:
                    data+=I(0xffffffff);continue
                for bio,key,y,h,_ in tiles[x,z]:
                    flags=0x100000|((y&255)<<12)|(((y>>8)&15)<<25)
                    extra=b''
                    if key[0]!='minecraft:grass_block':
                        flags|=1
                        if key not in states:
                            flags|=0x200000;states[key]=I(len(states));extra=nbt(key)
                        else:extra=states[key]
                    if h>y:
                        flags|=0x1000002
                        extra+=bytes([h&255,1])+I(min(15,h-y)<<11)
                    if bio not in biomes:
                        flags|=0x400000;biomes[bio]=I(len(biomes));extra+=utf(bio)
                    else:extra+=biomes[bio]
                    data+=I(flags)+extra
                data+=bytes.fromhex('017fffffff1e')
    return data

@lru_cache(None)
def state(key):
    return 'AIR' if key==AIR else key[0]+'_STATE_'+''.join('{'+k+':'+v+'}' for k,v in key[1])
def dh(tiles,x,z):
    palette={}
    grid=[None]*4096
    gen=bytearray(4096)
    for (tx,tz),pixels in tiles.items():
        for i,(bio,_,__,___,runs) in enumerate(pixels):
            j=(tx*16+i//16)*64+tz*16+i%16
            gen[j]=9
            grid[j]=[(palette.setdefault((bio,k),len(palette)),n,lum) for k,n,lum in runs]
    compress=zs.ZstdCompressor(level=2).compress
    def encode(ids):
        count=bytearray();keys=bytearray();sizes=bytearray();delta=bytearray();light=bytearray()
        prev=0
        for j in ids:
            runs=grid[j]
            if not runs:count.append(0);continue
            count+=var(len(runs))
            top=sum(n for _,n,_ in runs)
            diff=top-prev
            if diff:delta+=var(2*diff if diff>0 else -2*diff-1)
            for i,(k,n,lum) in enumerate(runs):
                # Initial pattern recognised by the lighting pass in horizons.build.
                value=(lum<<4)|(15 if i<2 else 0)
                keys+=var(k*4+2*bool(value)+int(i==0 and diff!=0))
                sizes+=var(n)
                if value:light.append(value)
            prev=0
        return compress(count+keys+sizes+delta+light)
    main=encode(i*64+j for i in range(1,63) for j in range(1,63))
    edges=[encode(r) for r in (range(0,4096,64),range(63,4096,64),range(4032,4096),range(64))]
    mapping=compress(I(len(palette))+b''.join(utf(b+'_DH-BSW_'+state(k)) for b,k in palette))
    now=int(time.time()*1000)
    checksum=zlib.crc32(main+mapping)&0x7fffffff
    return (0,x,z,0,checksum,main,compress(gen),compress(bytes(bool(a) for a in gen)),mapping,3,4,1,now,now,0,*edges,0)

def region(path,xa,dh_on):
    rx,rz=map(int,path.stem.split('.')[1:])
    d=path.read_bytes();groups={};rows=[];num=0
    if len(d)<8192:raise ValueError('En-tête tronqué')
    for i in range(1024):
        pos=int.from_bytes(d[4*i:4*i+3],'big')*4096
        if not pos:continue
        size=int.from_bytes(d[pos:pos+4],'big')
        mode=d[pos+4]
        if pos<8192 or size<2 or pos+4+size>len(d):raise ValueError('Chunk tronqué')
        raw=d[pos+5:pos+4+size]
        if mode in (1,2):raw=zlib.decompress(raw,47)
        elif mode!=3:raise ValueError(f'Compression MCA {mode} non gérée')
        x,z=i%32,i//32
        groups.setdefault((x//4,z//4),{})[x%4,z%4]=chunk(raw,rx*32+x,rz*32+z)
        num+=1
    if dh_on:
        for (x,z),tiles in groups.items():rows.append(dh(tiles,rx*8+x,rz*8+z))
    buf=io.BytesIO()
    if xa and num:
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as f:f.writestr('region.xaero',xaero(groups))
    return f'{rx}_{rz}',num,buf.getvalue(),rows

def run(src,dst,workers=2,xa=True,distant=True,log=print,control=lambda:0):
    src=Path(src)
    if src.suffix.lower()=='.sqlite':
        dest=Path(dst)/time.strftime('WorldMap-DH-%Y%m%d-%H%M%S')
        dest.mkdir(parents=True,exist_ok=False)
        with (dest/'journal.txt').open('w',encoding='utf8') as journal:
            def report(msg):
                log(msg);print(msg,file=journal,flush=True)
            report('WorldMap 0.3 • Conversion SQLite seule • Xaero inchangé')
            horizons.build(src,dest/'DistantHorizons.sqlite',workers,report,control)
        return dest
    if src.is_dir() and (src/'region').is_dir():src=src/'region'
    paths=[p for p in ([src] if src.is_file() else sorted(src.glob('r.*.mca'))) if re.fullmatch(r'r\.-?\d+\.-?\d+\.mca',p.name)]
    if not paths or not (xa or distant):raise ValueError('Sélectionnez un dossier region et au moins un format.')
    dest=Path(dst)/time.strftime('WorldMap-%Y%m%d-%H%M%S')
    dest.mkdir(parents=True,exist_ok=False)
    if xa:(dest/'Xaero').mkdir()
    db=None
    if distant:
        file=dest/'Niveau0.sqlite'
        horizons.new_database(file)
        db=sqlite3.connect(file)
    start=time.monotonic();done=total=err=0
    log(str(dest))
    try:
        with cf.ProcessPoolExecutor(max_workers=workers) as pool, (dest/'journal.txt').open('w',encoding='utf8') as journal:
            pending={};todo=iter(paths)
            while True:
                flag=control()
                if flag==2:
                    log('Arrêt demandé. Export partiel.');break
                if flag==0:
                    while len(pending)<workers:
                        path=next(todo,None)
                        if path is None:break
                        pending[pool.submit(region,path,xa,distant)]=path
                if not pending:
                    if flag==1:time.sleep(.25);continue
                    break
                for f in cf.wait(pending,timeout=.3,return_when=cf.FIRST_COMPLETED).done:
                    path=pending.pop(f);done+=1
                    try:
                        name,n,data,rows=f.result()
                    except Exception as e:
                        err+=1;msg=f'Erreur {path.name} : {e}';log(msg);print(msg,file=journal,flush=True);continue
                    if data:(dest/'Xaero'/(name+'.zip')).write_bytes(data)
                    if db:
                        with db:db.executemany('insert into FullData values ('+','.join(['?']*20)+')',rows)
                    total+=n
                    elapsed=time.monotonic()-start
                    msg=f'{done}/{len(paths)}  •  {path.name}  •  {n} chunks  •  {total/elapsed:.1f} chunks/s  •  reste ≈ {int(elapsed*(len(paths)-done)/done)} s'
                    print(msg,file=journal,flush=True);log(msg)
        if db:
            db.close();db=None
            if control()!=2 and done==len(paths) and total>0 and not err:
                with (dest/'journal.txt').open('a',encoding='utf8') as journal:
                    def report(msg):
                        print(msg,file=journal,flush=True);log(msg)
                    horizons.build(file,dest/'DistantHorizons.sqlite',workers,report,control)
                file.unlink()
            else:log('Pas de base finale DH • vérifier le journal et les régions sources.')
        log(f'{total} chunks exportés, {err} erreur(s), {len(paths)-done} région(s) non traitée(s).')
    finally:
        if db:db.close()
    return dest

def gui():
    import tkinter as tk
    from tkinter import filedialog,ttk
    import threading,queue
    w=tk.Tk();w.title('WorldMap 0.3  •  Java Edition 1.21.1');w.geometry('860x555')
    frame=ttk.Frame(w,padding=20);frame.pack(fill='both',expand=True);frame.columnconfigure(0,weight=1)
    ttk.Label(frame,text='WorldMap 0.3  •  Éclairage DH',font=('Segoe UI',18,'bold')).grid(row=0,column=0,sticky='w')
    src=tk.StringVar();dst=tk.StringVar(value=str(Path.home()))
    def choose(v,file=False):
        p=filedialog.askopenfilename(filetypes=[('Base Distant Horizons','*.sqlite')] if file==2 else [('Région','*.mca')]) if file else filedialog.askdirectory()
        if p:v.set(p)
    for i,(v,title) in enumerate([(src,'Source • dossier region, fichier .mca ou base SQLite DH'),(dst,'Destination • un nouveau dossier sera créé')]):
        ttk.Label(frame,text=title).grid(row=1+i*2,column=0,sticky='w',pady=(12,3))
        ttk.Entry(frame,textvariable=v).grid(row=2+i*2,column=0,sticky='ew')
        ttk.Button(frame,text='Dossier…',command=lambda v=v:choose(v)).grid(row=2+i*2,column=1)
    ttk.Button(frame,text='MCA…',command=lambda:choose(src,True)).grid(row=2,column=2)
    ttk.Button(frame,text='Réparer DH…',command=lambda:choose(src,2)).grid(row=2,column=3)
    ttk.Label(frame,text='Réparer DH…  •  Corrige les ombres et recalcule les LOD dans un nouveau fichier. Xaero reste intact.').grid(row=9,column=0,columnspan=4,sticky='w',pady=8)
    opts=ttk.Frame(frame);opts.grid(row=5,column=0,columnspan=4,sticky='w',pady=14)
    xa=tk.BooleanVar(value=True);dhv=tk.BooleanVar(value=True);jobs=tk.StringVar(value='2')
    for v,l in [(xa,'Xaero • surface'),(dhv,'Distant Horizons • expérimental')]:
        ttk.Checkbutton(opts,text=l,variable=v).pack(side='left',padx=5)
    ttk.Label(opts,text='Processus').pack(side='left',padx=6)
    ttk.Spinbox(opts,from_=1,to=8,textvariable=jobs,width=4).pack(side='left')
    bar=ttk.Progressbar(frame);bar.grid(row=6,column=0,columnspan=4,sticky='ew')
    out=tk.Text(frame,height=8,wrap='word',font=('Consolas',10));out.grid(row=7,column=0,columnspan=4,sticky='ew',pady=10)
    q=queue.Queue();flag=[0]
    def worker(args):
        try:run(*args,log=q.put,control=lambda:flag[0])
        except Exception as e:q.put('Erreur : '+str(e))
        finally:q.put(None)
    def start():
        if not src.get() or not dst.get() or not jobs.get().isdigit() or not 1<=int(jobs.get())<=8:
            q.put('Vérifier les dossiers et le nombre de processus (1 à 8).');return
        flag[0]=0;bar['value']=0;go.config(state='disabled');pause.config(state='normal',text='Pause');stop.config(state='normal')
        threading.Thread(target=worker,args=((src.get(),dst.get(),int(jobs.get()),xa.get(),dhv.get()),),daemon=True).start()
    def diagnostic():
        folder=filedialog.askdirectory(title='Choisir Distant_Horizons_server_data ou le dossier du profil')
        if not folder:return
        try:horizons.diagnose(folder,q.put)
        except Exception as e:q.put(str(e))
    ttk.Button(frame,text='Diagnostic DH…',command=diagnostic).grid(row=8,column=3)
    def toggle():
        flag[0]=1-flag[0];pause.config(text='Reprendre' if flag[0] else 'Pause')
    def cancel():
        flag[0]=2;pause.config(state='disabled')
    go=ttk.Button(frame,text='Générer',command=start);go.grid(row=8,column=0,sticky='w')
    pause=ttk.Button(frame,text='Pause',command=toggle,state='disabled');pause.grid(row=8,column=1)
    stop=ttk.Button(frame,text='Arrêter',command=cancel,state='disabled');stop.grid(row=8,column=2)
    def poll():
        while not q.empty():
            m=q.get()
            if m is None:
                go.config(state='normal');pause.config(state='disabled');stop.config(state='disabled');continue
            match=re.match(r'(\d+)/(\d+)',m)
            if match:bar['value']=100*int(match[1])/int(match[2])
            out.insert('end',m+'\n');out.see('end')
        w.after(150,poll)
    poll();w.mainloop()
if __name__=='__main__':
    if len(sys.argv)>2:run(*sys.argv[1:3],int(sys.argv[3]) if len(sys.argv)>3 else 2)
    else:gui()
