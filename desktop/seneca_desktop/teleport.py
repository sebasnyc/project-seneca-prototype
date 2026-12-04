"""Small, deterministic placement policy; never leaves the usable desktop."""
import math
from .geometry import clamp_position

def destination(works,size,current,random):
    w,h=size
    eligible=[r for r in works if r.width>=w and r.height>=h]
    if not eligible:return None
    candidates=[]
    for _ in range(12):
        area=eligible[min(len(eligible)-1,int(random()*len(eligible)))]
        p=clamp_position(round(area.x+random()*(area.width-w)),round(area.y+random()*(area.height-h)),w,h,area)
        candidates.append(p)
        if math.dist(p,current)>=max(140,w):return p
    return max(candidates,key=lambda p:math.dist(p,current))
