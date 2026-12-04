"""Screen-safe placement in Qt logical pixels (including negative monitor origins)."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int


def clamp_position(x: int, y: int, width: int, height: int, work: Rect) -> tuple[int, int]:
    return (
        max(work.x, min(x, work.x + max(0, work.width - width))),
        max(work.y, min(y, work.y + max(0, work.height - height))),
    )


def home_position(width: int, height: int, work: Rect, margin: int = 20) -> tuple[int, int]:
    return clamp_position(work.x + work.width - width - margin,
                          work.y + work.height - height - margin, width, height, work)


def chat_positions(anchor,work,quick_size,bubble_size):
    """Choose recoverable neighboring windows with minimum overlap on small screens."""
    qw,qh=quick_size;bw,bh=bubble_size;gap=10
    candidates=[(anchor.x+(anchor.width-qw)/2,anchor.y+anchor.height+gap),
                (anchor.x+(anchor.width-qw)/2,anchor.y-qh-gap),
                (anchor.x-qw-gap,anchor.y+anchor.height-qh),
                (anchor.x+anchor.width+gap,anchor.y+anchor.height-qh)]
    def overlap(a,b):return max(0,min(a.x+a.width,b.x+b.width)-max(a.x,b.x))*max(0,min(a.y+a.height,b.y+b.height)-max(a.y,b.y))
    best=None
    for qi,(x,y) in enumerate(candidates):
        qx,qy=clamp_position(round(x),round(y),qw,qh,work);qrect=Rect(qx,qy,qw,qh)
        bubbles=[(anchor.x-bw-gap,anchor.y),(anchor.x+anchor.width+gap,anchor.y),
                 (qx,qy-bh-gap),(qx,qy+qh+gap)]
        for bi,(x2,y2) in enumerate(bubbles):
            bx,by=clamp_position(round(x2),round(y2),bw,bh,work);brect=Rect(bx,by,bw,bh)
            score=1000*overlap(qrect,brect)+10*(overlap(qrect,anchor)+overlap(brect,anchor))
            score+=5*(abs(qx-x)+abs(qy-y)+abs(bx-x2)+abs(by-y2))+qi*100+bi
            candidate=(score,(qx,qy),(bx,by))
            if best is None or candidate[0]<best[0]:best=candidate
    return best[1],best[2]


def companion_bubble_position(anchor, work, width, height):
    """Prefer the nearest side that fits without covering the companion."""
    sides = [
        (anchor.x-width-10, anchor.y+anchor.height-height),
        (anchor.x+anchor.width+10, anchor.y+anchor.height-height),
        (anchor.x+(anchor.width-width)//2, anchor.y-height-10),
        (anchor.x+(anchor.width-width)//2, anchor.y+anchor.height+10),
    ]

    def cost(candidate):
        x, y = clamp_position(*candidate, width, height, work)
        overlap_width = max(0, min(x+width, anchor.x+anchor.width)-max(x, anchor.x))
        overlap_height = max(0, min(y+height, anchor.y+anchor.height)-max(y, anchor.y))
        return overlap_width*overlap_height, abs(candidate[0]-x)+abs(candidate[1]-y)

    return clamp_position(*min(sides, key=cost), width, height, work)
