"""Deterministic connected groups and focused neighborhoods for the note map."""
from collections import deque
from math import cos,pi,sin,sqrt


def neighbors(nodes,edges):
    links={node['id']:set() for node in nodes}
    for edge in edges:
        start,end=edge['from_id'],edge['to_id']
        if start in links and end in links and start!=end:
            links[start].add(end)
            links[end].add(start)
    return links


def layers_from(start, links, depth=None):
    if start not in links:
        return []
    layers=[]
    queue=deque([(start,0)])
    seen={start}
    while queue:
        identity,distance=queue.popleft()
        if distance==len(layers):
            layers.append([])
        layers[distance].append(identity)
        if depth is not None and distance==depth:
            continue
        for other in sorted(links[identity]-seen):
            seen.add(other)
            queue.append((other,distance+1))
    return layers


def arrange_map(links,focus=None,depth=None):
    if not links:
        return {}
    groups=[]
    if depth is not None and focus in links:
        groups.append(layers_from(focus,links,depth))
    else:
        remaining=set(links)
        order=sorted(links,key=lambda identity:(-len(links[identity]),identity))
        for identity in order:
            if identity in remaining:
                layers=layers_from(identity,links)
                remaining.difference_update(node for layer in layers for node in layer)
                groups.append(layers)
    positions={}
    drawings=[]
    for layers in groups:
        location={layers[0][0]:(0.,0.)}
        radius=0.
        for level,layer in enumerate(layers[1:],1):
            radius=max(radius+161,len(layer)*203/(2*pi))
            for index,identity in enumerate(layer):
                angle=2*pi*index/len(layer)-pi/2+level*.24
                location[identity]=(radius*cos(angle),radius*sin(angle))
        x_extent=max(abs(x) for x,_ in location.values())+101
        y_extent=max(abs(y) for _,y in location.values())+53
        drawings.append((location,x_extent,y_extent))
    width=max(520,sqrt(sum(4*x*y for _,x,y in drawings))*1.3)
    cursor_x=cursor_y=row_height=0
    for location,horizontal,vertical in drawings:
        if cursor_x and cursor_x+2*horizontal>width:
            cursor_x=0
            cursor_y+=row_height+48
            row_height=0
        for identity,(x,y) in location.items():
            positions[identity]=(x+cursor_x+horizontal,y+cursor_y+vertical)
        cursor_x+=2*horizontal+28
        row_height=max(row_height,2*vertical)
    return positions
