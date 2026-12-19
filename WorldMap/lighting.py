"""Surface skylight for WorldMap exports, calculated on the full-resolution grid."""
from functools import lru_cache
import numpy as np

CLEAR=set("""air cave_air void_air glass glass_pane short_grass grass tall_grass fern large_fern
dead_bush vine hanging_roots glow_lichen ladder iron_bars torch wall_torch soul_torch soul_wall_torch
redstone_torch redstone_wall_torch lantern soul_lantern chain sugar_cane bamboo bamboo_sapling
light sunflower lilac peony rose_bush dandelion poppy azure_bluet blue_orchid cornflower oxeye_daisy
lily_of_the_valley allium wither_rose pink_petals snow moss_carpet lily_pad pointed_dripstone
red_mushroom brown_mushroom cobweb sweet_berry_bush end_rod wheat carrots potatoes beetroots
weeping_vines weeping_vines_plant twisting_vines twisting_vines_plant cave_vines cave_vines_plant
small_dripleaf big_dripleaf big_dripleaf_stem spore_blossom rail powered_rail redstone_wire
azalea flowering_azalea fire soul_fire scaffolding flower_pot tripwire""".split())
DIM=set('water kelp kelp_plant seagrass tall_seagrass bubble_column ice frosted_ice sea_pickle'.split())
@lru_cache(maxsize=16384)
def opacity(entry):
    raw=entry[2:].split(b'_DH-BSW_',1)[-1].decode('utf8','replace')
    block=raw.split('_STATE_',1)[0].split(':')[-1].lower()
    if block in DIM or '{waterlogged:true}' in raw:return 1
    if block in CLEAR or block.endswith(('_sapling','_pane','_stained_glass','_tulip','_orchid','_flower','_carpet','_sign','_wall','_button','_pressure_plate','_torch','_banner','_coral_fan','_roots')):return 0
    if block.endswith(('_stairs','_slab','_door','_trapdoor')) and '{type:double}' not in raw:return 0
    return 15

def neighbors(col,y,height,clear):
    # Two vertical intervals overlap when the base of one lies in the other.
    # Only horizontal neighbours can carry light between columns.
    idx=np.flatnonzero(clear)[::-1]
    if not len(idx):return idx,idx
    stride=16384
    key=-col[idx]*stride+y[idx]
    end=key+height[idx]
    sources=[];destinations=[]
    c=col[idx]
    for step,valid in ((64,c<4032),(-64,c>=64),(1,c%64<63),(-1,c%64>0)):
        i=np.flatnonzero(valid)
        pos=key[i]-step*stride
        j=np.searchsorted(key,pos,side='right')-1
        keep=(j>=0)&(pos<end[j])
        sources.append(idx[i[keep]]);destinations.append(idx[j[keep]])
    return np.concatenate(sources),np.concatenate(destinations)

def relight(names,counts,runs,*,force=False):
    """Update sky nibble only. Leave already lit columns and block light intact."""
    if len(runs)==0:return 0
    ids,height,y,light=runs.T
    starts=np.cumsum(counts)-counts
    col=np.repeat(np.arange(len(counts)),counts)
    pos=np.arange(len(ids))-starts[col]
    sky=light&15
    wrong=sky!=np.where(pos<2,15,0)
    good=np.bincount(col[wrong],minlength=len(counts))>0
    if not force and np.all(good|(counts<=2)):return 0
    op=np.array([opacity(e) for e in names],dtype='i8')[ids]
    clear=op==0
    # Open sky, including glass and thin foliage above the first obstruction.
    total=np.cumsum(op*height)
    above=total-op*height
    direct=above-above[starts[col]]
    result=np.where(clear&(direct==0),15,0)
    a,b=neighbors(col,y,height,clear)
    # Light can enter through the side of any air interval. Both directions
    # are evaluated from the previous pass so the result is order independent.
    if len(a):
        src=np.r_[a,b];dst=np.r_[b,a]
        for level in range(15,1,-1):
            match=(result[src]==level)&(result[dst]<level-1)
            if not match.any():break
            result[dst[match]]=level-1
    below=np.flatnonzero(clear&(pos>0)&np.roll(clear,1))
    result[below]=np.maximum(result[below],result[below-1])
    # A lit transparent interval illuminates its floor. Adjacent solid
    # layers attenuate sunlight in proportion to the intervening thickness.
    opaque=np.flatnonzero(~clear&(pos>0))
    left=opaque
    for _ in range(15):
        if not len(left):break
        top=left-1
        result[left]=np.maximum(0,result[top]-op[top]*height[top])
        left=left[(op[top]>0)&(op[top]<15)]
    result[pos==0]=15
    if not force:result[good[col]]=sky[good[col]]
    runs[:,3]=(light&240)|result
    return int(np.count_nonzero(result!=sky))
