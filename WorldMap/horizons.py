"""Lecture et réencodage de FullData v3, Zstandard. Grille X puis Z."""
import sqlite3, time, io, concurrent.futures as cf
from pathlib import Path
import numpy as np
import lighting
import zstandard as zs

A=np.arange(4096).reshape(64,64)
PARTS=(A[1:-1,1:-1].ravel(),A[:,0],A[:,-1],A[-1,:],A[0,:])
INSERT='INSERT INTO FullData VALUES ('+','.join(['?']*20)+')'
# Each entry contains an encoded palette reference, height, bottom, light byte.
def check(ok,why):
    if not ok:raise ValueError(why)
def expand(b):
    return zs.ZstdDecompressor().decompress(b,max_output_size=128*1024*1024)
def unpack(d,at,n):
    if n==0:return np.empty(0,dtype=np.int64),at
    ends=np.flatnonzero(d[at:]<128)[:n]
    check(len(ends)==n,'Varint tronqué')
    start=np.r_[0,ends[:-1]+1]
    widths=ends-start
    check(widths.max()<5,'Varint trop long')
    v=d[at+start].astype(np.int64)&127
    for k in range(1,int(widths.max())+1):
        m=np.flatnonzero(widths>=k)
        v[m]|=(d[at+start[m]+k].astype(np.int64)&127)<<(k*7)
    return v,at+int(ends[-1])+1
def pack(v):
    v=np.asarray(v,dtype=np.int64)
    if not v.size:return b''
    if v.max()<128:return v.astype('u1').tobytes()
    size=1+(v>=128).astype('i4')+(v>=16384)+(v>=2097152)+(v>=268435456)
    end=size.cumsum()
    buf=np.empty(end[-1],dtype='u1')
    start=end-size
    for k in range(int(size.max())):
        m=np.flatnonzero(size>k)
        buf[start[m]+k]=((v[m]>>(7*k))&127)|((size[m]>k+1).astype('i4')<<7)
    return buf.tobytes()
def spans(count):
    return np.r_[0,np.cumsum(count)]
def gather(count,ids):
    offsets=spans(count)
    lengths=count[ids]
    return np.arange(lengths.sum())+np.repeat(offsets[ids]-spans(lengths)[:-1],lengths)
def read_part(blob,n):
    d=np.frombuffer(expand(blob),dtype='u1')
    count,at=unpack(d,0,n)
    size=int(count.sum())
    check(count.max()<=4096 and size<=len(d)//2,'Nombre de segments invalide')
    tags,at=unpack(d,at,size)
    h,at=unpack(d,at,size)
    delta=tags&1!=0
    values,at=unpack(d,at,int(delta.sum()))
    diffs=-h
    diffs[delta]+=(values>>1)^-(values&1)
    y=np.cumsum(diffs)
    lit=tags&2!=0
    light=np.zeros(size,dtype='i8')
    check(len(d)-at==lit.sum(),'Éclairage incohérent')
    light[lit]=d[at:]
    check(np.all((h>0)&(h<4096)&(y>=0)&(y<4096)),'Coordonnées verticales invalides')
    return count,np.column_stack((tags>>2,h,y,light))
def write_part(count,data,idx,compress):
    selected=data[gather(count,idx)]
    ids,h,y,light=selected.T
    gap=y+h
    gap[1:]-=y[:-1]
    val=gap[gap!=0]
    tags=(ids<<2)|((light!=0).astype('i8')<<1)|(gap!=0)
    return compress(pack(count[idx])+pack(tags)+pack(h)+pack((val<<1)^(val>>63))+light[light!=0].astype('u1').tobytes())
def palette(blob):
    f=io.BytesIO(expand(blob))
    n=int.from_bytes(f.read(4),'big')
    check(0<n<2**23,'Palette incorrecte')
    result=[]
    for _ in range(n):
        size=f.read(2);s=f.read(int.from_bytes(size,'big'))
        check(len(s)==int.from_bytes(size,'big') and b'_DH-BSW_' in s,'Palette incomplète')
        result.append(size+s)
    check(not f.read(),'Fin de palette inattendue')
    return result
def read(row):
    check(row[9:11]==(3,4),'Format DH attendu : v3, compression 4. Utiliser l’export 0.1.')
    names=palette(row[8])
    gen=np.frombuffer(expand(row[6]),'u1')
    world=np.frombuffer(expand(row[7]),'u1')
    check(len(gen)==len(world)==4096,'Taille de grille invalide')
    counts=np.zeros(4096,dtype='i8')
    offsets=np.zeros(4096,dtype='i8')
    arrays=[];offset=0
    for blob,idx in zip((row[5],*row[15:19]),PARTS):
        cnt,data=read_part(blob,len(idx))
        counts[idx]=cnt
        offsets[idx]=offset+spans(cnt)[:-1]
        offset+=len(data);arrays.append(data)
    full=np.vstack(arrays)
    runs=full[np.arange(counts.sum())+np.repeat(offsets-spans(counts)[:-1],counts)]
    check(not len(runs) or runs[:,0].max()<len(names),'Référence hors palette')
    return names,counts,runs,gen,world

# Java Long.hashCode, List.hashCode and Arrays.deepHashCode (overflow mod 2**32).
POW=np.multiply.accumulate(np.r_[1,np.full(4096,31)],dtype=np.uint32)
def list_hash(a):
    return int(POW[len(a)])+int(np.dot(a.astype('uint32'),POW[len(a)-1::-1]))
def checksum(l,x,z,counts,runs,gen,world):
    pos=(l+6)|((x&0xfffffff)<<8)|((z&0xfffffff)<<36)
    ids,h,y,light=runs.T
    bits=ids^h^(y<<12)^(light<<24)
    ind=np.flatnonzero(counts)
    ends=counts.cumsum()
    col=POW[counts].copy()
    if ind.size:
        vals=bits.astype('u4')*POW[np.repeat(ends,counts)-1-np.arange(len(bits))]
        col[ind]+=np.add.reduceat(vals,(ends-counts)[ind],dtype=np.uint32)
    value=(((pos^(pos>>32))*31+list_hash(col))*17+list_hash(gen))*43+list_hash(world)
    return ((value+2147483648)%4294967296)-2147483648
def write(level,x,z,names,counts,runs,gen,world):
    compress=zs.ZstdCompressor(level=3).compress
    blob,*edges=[write_part(counts,runs,idx,compress) for idx in PARTS]
    mapping=compress(len(names).to_bytes(4,'big')+b''.join(names))
    stamp=int(time.time()*1000)
    code=checksum(level,x,z,counts,runs,gen,world)
    return (level,x,z,0,code,blob,compress(gen.tobytes()),compress(world.tobytes()),mapping,3,4,0,stamp,stamp,0,*edges,0)
def parent(level,x,z,children):
    # For each 2x2 square choose one real column near the median surface.
    # A missing child never displaces a known column at the map boundary.
    palette_map={};arrays=[]
    counts=np.zeros(4096,dtype='i8');offsets=counts.copy()
    gen=np.zeros(4096,dtype='u1');world=gen.copy()
    offset=0
    for dx,dz,(names,cnt,runs,g,w) in children:
        valid=np.flatnonzero(cnt)
        if not len(valid):continue
        start=spans(cnt)[valid]
        heights=np.full(4096,-100000,dtype='i8')
        heights[valid]=runs[start,2]
        heights[valid[cnt[valid]==1]]=-1
        sq=A.reshape(32,2,32,2).transpose(0,2,1,3).reshape(-1,4)
        scores=heights[sq]
        present=(scores>-100000).sum(axis=1)
        median=np.sort(scores,axis=1)[np.arange(1024),np.minimum(3,4-(present+1)//2)]
        pick=sq[np.arange(1024),abs(scores-median[:,None]).argmin(axis=1)]
        out=A[dx*32:dx*32+32,dz*32:dz*32+32].ravel()
        counts[out]=cnt[pick]
        offsets[out]=offset+spans(cnt[pick])[:-1]
        gen[out]=g[pick];world[out]=w[pick]
        selected=runs[gather(cnt,pick)]
        used,back=np.unique(selected[:,0],return_inverse=True)
        ids=[palette_map.setdefault(names[k],len(palette_map)) for k in used]
        selected[:,0]=np.array(ids)[back.ravel()]
        arrays.append(selected);offset+=len(selected)
    check(bool(arrays),'Section vide')
    data=np.vstack(arrays)[np.arange(offset)+np.repeat(offsets-spans(counts)[:-1],counts)]
    return write(level,x,z,list(palette_map),counts,data,gen,world)

def process_group(job):
    level,x,z,rows=job
    children=[];changed=[];adjusted=0
    for row in rows:
        try:
            d=read(row)
            if level==1:
                delta=lighting.relight(*d[:3])
                if delta:
                    adjusted+=delta
                    lit=write(0,row[1],row[2],*d)
                    changed.append((*row[:4],*lit[4:13],row[13],*lit[14:]))
                else:
                    code=checksum(0,row[1],row[2],*d[1:])
                    changed.append((*row[:4],code,*row[5:11],0,*row[12:14],0,*row[15:19],0))
            children.append((row[1]%2,row[2]%2,d))
        except Exception as e:
            raise ValueError(f'Section {row[:3]} : {e}') from e
    result=parent(level,x,z,children)
    return changed+[result],adjusted

def new_database(path):
    """Build a clean template on the local machine."""
    script=Path(__file__).with_name('schema.sql').read_text(encoding='utf-8')
    with path.open('xb'):
        pass
    db=sqlite3.connect(path)
    try:
        db.executescript('BEGIN;\n'+script+'\nCOMMIT;')
    finally:
        db.close()

def build(src,output,jobs,log,control):
    src=Path(src).resolve()
    check(src.is_file(),'Base source manquante')
    for ext in ('-wal','-journal'):
        extra=Path(str(src)+ext)
        check(not extra.exists() or extra.stat().st_size==0,'Fermer Minecraft. Le fichier compagnon contient des écritures en attente. Ne pas le supprimer. Utiliser une sauvegarde fermée proprement.')
    check(not output.exists(),'Destination déjà utilisée')
    temp=output.with_suffix('.part')
    check(not temp.exists(),'Fichier de travail déjà présent')
    original=sqlite3.connect(src.as_uri()+'?mode=ro&immutable=1',uri=True)
    target=None
    try:
        cols=[r[1] for r in original.execute('pragma table_info(FullData)')]
        check(len(cols)==20 and cols[:3]==['DetailLevel','PosX','PosZ'] and cols[-1]=='Regenerate','Schéma inattendu. Choisir la base WorldMap 0.1.')
        check(original.execute('pragma quick_check').fetchone()==('ok',),'Fichier endommagé')
        initial=dict(original.execute('SELECT DetailLevel,count(*) FROM FullData GROUP BY DetailLevel ORDER BY 1'))
        log('Source • '+str(src))
        log('Sections trouvées • '+('   '.join(f'L{l} = {n}' for l,n in initial.items()) or 'aucune'))
        xy=set(original.execute('SELECT PosX,PosZ FROM FullData WHERE DetailLevel=0'))
        check(len(xy)>0,'Aucune section de niveau 0. Utiliser une base contenant le terrain détaillé ou sélectionner le dossier region.')
        if any(l!=0 for l in initial):
            log('Niveaux éloignés déjà présents. Reconstruction dans un nouveau fichier à partir du niveau 0 uniquement.')
            log('Les zones sans niveau 0 ne seront pas reprises. La base source reste intacte.')
        adjusted=0
        expected={0:len(xy)}
        new_database(temp)
        target=sqlite3.connect(temp)
        target.execute('pragma cache_size=-32768')
        log('Éclairage • correction des ombres des anciens exports, puis reconstruction des 8 niveaux.')
        log(f'Niveau 0 • {len(xy)} sections à traiter')
        with cf.ProcessPoolExecutor(max_workers=jobs) as pool:
            for level in range(1,9):
                source=original if level==1 else target
                groups=sorted(set((x//2,z//2) for x,z in xy))
                expected[level]=len(groups)
                pending={};n=done=0
                while done<len(groups):
                    flag=control()
                    if flag==2:raise InterruptedError('Calcul interrompu. Aucune base incomplète publiée.')
                    if flag==0:
                        while n<len(groups) and len(pending)<jobs*2:
                            x,z=groups[n];n+=1
                            rows=source.execute('select * from FullData where DetailLevel=? and PosX in (?,?) and PosZ in (?,?) order by PosX,PosZ',(level-1,x*2,x*2+1,z*2,z*2+1)).fetchall()
                            check(rows,'Niveau précédent incomplet')
                            pending[pool.submit(process_group,(level,x,z,rows))]=(x,z)
                    if not pending:time.sleep(.15);continue
                    for f in cf.wait(pending,timeout=.25,return_when=cf.FIRST_COMPLETED).done:
                        pending.pop(f)
                        batch,delta=f.result();adjusted+=delta
                        target.executemany(INSERT,batch);done+=1
                        if done%64==0:target.commit()
                        if done==len(groups) or done%max(1,len(groups)//40)==0:
                            log(f'{done}/{len(groups)}  •  DH niveau {level}/8')
                target.commit()
                if level==1:log(f'Éclairage du ciel • {adjusted} segments corrigés au niveau 0')
                xy=groups
        check(target.execute('pragma integrity_check').fetchone()==('ok',),'Intégrité SQLite incorrecte')
        totals=target.execute('select DetailLevel,count(*) from FullData group by DetailLevel').fetchall()
        check(dict(totals)==expected,'Nombre de sections incorrect après la reconstruction')
        log('Résultat • '+'   '.join(f'L{l} = {n}' for l,n in totals))
        for level,_ in totals:
            row=target.execute('select * from FullData where DetailLevel=? limit 1',(level,)).fetchone()
            check(checksum(*row[:3],*read(row)[1:])==row[4],'Contrôle DH en échec')
        target.close();target=None
        temp.rename(output)
        log('Base DH prête • '+str(sum(n for _,n in totals))+' sections, niveaux 0 à 8')
        log(str(output))
    finally:
        if target:target.close()
        original.close()
        if temp.exists():temp.unlink()

def diagnose(folder,log):
    """List only DH databases below a selected profile; never write to them."""
    root=Path(folder)
    if (root/'Distant_Horizons_server_data').is_dir():
        root=root/'Distant_Horizons_server_data'
    files=sorted(root.rglob('DistantHorizons.sqlite'),key=lambda f:f.stat().st_mtime,reverse=True)
    if not files:log('Aucune base trouvée. Sélectionner Distant_Horizons_server_data dans le profil du jeu.')
    for f in files:
        stamp=time.strftime('%d/%m/%Y %H:%M:%S',time.localtime(f.stat().st_mtime))
        log(f'{stamp} • {f.relative_to(root)} • {f.stat().st_size/1048576:.1f} Mio')
        if any(Path(str(f)+s).exists() for s in ('-wal','-journal')):
            log('Fichiers de transaction présents. Fermer le jeu et contrôler le dossier.');continue
        db=sqlite3.connect(f.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            rows=db.execute('SELECT DetailLevel,count(*) FROM FullData GROUP BY DetailLevel ORDER BY 1').fetchall()
            log('Sections par niveau • '+'   '.join(f'L{l} = {n}' for l,n in rows))
            if not rows:log('Base vide.')
            elif len(rows)==1 and rows[0][0]==0:log('Niveau 0 uniquement.')
        except sqlite3.Error as e:log(str(e))
        finally:db.close()
