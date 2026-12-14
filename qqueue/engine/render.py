"""Quote reel renderer. Entry text: lines split by ' / ', *word* = accent colour.
go(entry, style, out_mp4, music_wav, seed, handle)"""
import os, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H, FPS = 1080, 1920, 30
D = os.path.dirname(os.path.abspath(__file__))
F = lambda n, s, wt=None: _font(n, s, wt)
_fc = {}
def _font(n, s, wt):
    k = (n, s, wt)
    if k not in _fc:
        f = ImageFont.truetype(f'{D}/fonts/{n}.ttf', s)
        if wt:
            try: f.set_variation_by_axes([14, wt] if n == 'Inter' else [wt])
            except Exception: pass
        _fc[k] = f
    return _fc[k]

STYLES = ['noir', 'paper', 'remember', 'oneword', 'caps', 'chart', 'typewriter', 'moon']
PAL = {'noir': ((235, 235, 235), (230, 40, 40)), 'paper': ((30, 30, 30), (150, 20, 20)),
       'remember': ((240, 240, 240), (240, 140, 60)), 'oneword': ((240, 240, 240), (200, 200, 200)),
       'caps': ((240, 240, 240), (225, 25, 35)), 'chart': ((220, 220, 220), (255, 255, 255)),
       'typewriter': ((225, 225, 215), (240, 190, 90)), 'moon': ((230, 230, 240), (170, 190, 255))}

def toks(line):
    out = []
    for w in line.split():
        a = w.startswith('*') or w.rstrip('.,!?;:').endswith('*')
        out.append((w.replace('*', ''), a))
    return out

def wrap(tokens, font, maxw, d):
    lines, cur = [], []
    for t in tokens:
        test = ' '.join(x[0] for x in cur + [t])
        if cur and d.textlength(test, font=font) > maxw:
            lines.append(cur); cur = [t]
        else: cur.append(t)
    if cur: lines.append(cur)
    return lines

def text_block(line, font, col, acc, maxw, align='c', spacing=1.25, upper=False):
    """RGBA image of one quote line (wrapped), per-word accent."""
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    tk = [(w.upper() if upper else w, a) for w, a in toks(line)]
    rows = wrap(tk, font, maxw, d)
    asc, desc = font.getmetrics(); lh = int((asc + desc) * spacing)
    img = Image.new('RGBA', (maxw + 40, lh * len(rows) + 20), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img); sp = d.textlength(' ', font=font)
    for i, r in enumerate(rows):
        tw = sum(d.textlength(w, font=font) for w, _ in r) + sp * (len(r) - 1)
        x = 20 + ((maxw - tw) / 2 if align == 'c' else 0)
        for w, a in r:
            dr.text((x, 10 + i * lh), w, font=font, fill=acc if a else col)
            x += d.textlength(w, font=font) + sp
    return img

def fit(line, name, maxw, start, minsize, wt=None, upper=False, maxlines=4):
    s = start
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    while s > minsize:
        f = F(name, s, wt)
        tk = [(w.upper() if upper else w, a) for w, a in toks(line)]
        if len(wrap(tk, f, maxw, d)) <= maxlines: return f
        s -= 4
    return F(name, minsize, wt)

# ---------- backgrounds (float32 HxWx3, 0..1) ----------
def noise(rng, h, w, scale):
    small = rng.random((h // scale + 2, w // scale + 2)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255

def vignette(strength=.75):
    y, x = np.ogrid[:H, :W]
    r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 1.6)) ** 2)
    return np.clip(1 - strength * r ** 2, 0, 1).astype(np.float32)[..., None]

def bg_for(style, rng, bandr=(576, 1190)):
    v = vignette()
    if style == 'paper':
        n = noise(rng, H, W, 6) * .5 + noise(rng, H, W, 60) * .5
        base = (.60 + .10 * n)[..., None] * np.array([1, .98, .94], np.float32)
        band = np.zeros((H, W, 1), np.float32); band[int(bandr[0]):int(bandr[1])] = 1
        bk = np.full((H, W, 3), .04, np.float32)
        return bk * (1 - band) + base * band * (.85 + .15 * v)
    if style == 'oneword':
        return None  # animated smoke
    if style == 'moon':
        b = np.zeros((H, W, 3), np.float32)
        y, x = np.ogrid[:H, :W]; cx, cy = W * .72, H * .2
        r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        glow = np.exp(-(r / 260) ** 2) * .35 + (r < 110) * .85 * (1 - .25 * noise(rng, H, W, 30))
        b += glow[..., None] * np.array([.95, .95, 1.0], np.float32)
        st = rng.random((H, W)) > .9993
        b[st] = .8
        return b * v
    if style == 'chart':
        return np.full((H, W, 3), .03, np.float32) * v
    tint = {'noir': (.02, .02, .02), 'remember': (0, 0, 0), 'caps': (.03, .02, .02), 'typewriter': (.035, .035, .03)}[style]
    return np.ones((H, W, 3), np.float32) * np.array(tint, np.float32) * v

def smoke_frames(rng):
    big = noise(rng, H + 400, W + 400, 140) * .6 + noise(rng, H + 400, W + 400, 40) * .4
    big = np.asarray(Image.fromarray((big * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(28)), np.float32) / 255
    big = (big - big.min()) / (big.max() - big.min() + 1e-6)
    big = np.clip((big - .45) * 1.6, 0, 1) * .5
    return big, vignette(.9)

def paste(frame, img, x, y, alpha):
    if alpha <= 0: return
    a = img if isinstance(img, np.ndarray) else np.asarray(img, np.float32) / 255
    h, w = a.shape[:2]
    x0, y0 = max(0, int(x)), max(0, int(y)); x1, y1 = min(W, int(x) + w), min(H, int(y) + h)
    if x1 <= x0 or y1 <= y0: return
    sub = a[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)]
    al = sub[..., 3:4] * alpha
    frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - al) + sub[..., :3] * al

def ease(t): t = min(max(t, 0), 1); return 1 - (1 - t) ** 3

def chart_img(rng):
    im = Image.new('RGBA', (W, 700), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts, y = [], 520.0
    for i in range(70):
        x = 60 + i * (W - 120) / 69
        if i < 42: y += rng.normal(-1.5, 22)
        elif i < 46: y += 18
        else: y -= rng.normal(14, 18)
        y = min(max(y, 40), 640); pts.append((x, y))
    return im, pts

def go(entry, style, out, music, seed=0, handle='mind.after.midnight', mstart=0.0):
    rng = np.random.default_rng(seed)
    lines = [l.strip() for l in entry['text'].split(' / ') if l.strip()]
    author = entry.get('by')
    def merge(segs):
        out, cur = [], []
        for g in segs:
            cur.append(g)
            if g.rstrip('*')[-1:] in '.!?:;': out.append(' '.join(cur)); cur = []
        if cur: out.append(' '.join(cur))
        return out
    if style == 'oneword': lines = lines[:1] + (merge(lines[1:]) if len(lines) > 1 else [])
    elif style != 'caps': lines = merge(lines)
    col, acc = PAL[style]
    nwords = len(entry['text'].split())
    per = [max(1.4, .32 * len(l.split())) for l in lines]
    if style == 'typewriter': per = [max(1.2, len(l) * .055) for l in lines]
    t_in = .25
    starts = []; t = t_in
    for p in per: starts.append(t); t += p
    hold = 2.6 + .05 * nwords
    T = min(max(t + hold + (1.0 if author else 0), 6.5), 14)
    nf = int(T * FPS)
    # ---- prerender text ----
    blocks = []
    maxw = 880
    if style == 'noir':
        for l in lines: blocks.append(text_block(l, fit(l, 'Inter', maxw, 64, 42, 500), col, acc, maxw))
    elif style == 'paper':
        for l in lines: blocks.append(text_block(l, fit(l, 'PlayfairItalic', maxw, 76, 50, 400, maxlines=3), col, acc, maxw, align='l', spacing=1.1))
    elif style == 'remember':
        hdr = text_block(rng.choice(['Remember !', 'Never forget.', 'Note to self:', 'Read this twice.', 'Listen.']), F('Inter', 66, 300), col, col, maxw)
        for i, l in enumerate(lines):
            c = acc if (i == len(lines) - 1 and len(lines) > 1) else col
            blocks.append(text_block(l.replace('*', ''), fit(l, 'Inter', maxw, 52, 38, 400), c, acc, maxw, align='l'))
    elif style == 'oneword':
        blocks.append(text_block(lines[0], fit(lines[0], 'Cormorant', maxw, 170, 90, 700, maxlines=2), col, acc, maxw))
        for l in lines[1:]: blocks.append(text_block(l, fit(l, 'Inter', maxw, 48, 36, 400), (200, 200, 200), acc, maxw))
    elif style == 'caps':
        for l in lines: blocks.append(text_block(l, fit(l, 'Anton-Regular', maxw, 130, 72, upper=True, maxlines=4), acc if rng.random() < .5 else col, col if rng.random() < .5 else acc, maxw, spacing=1.05, upper=True))
    elif style == 'chart':
        for l in lines: blocks.append(text_block(l, fit(l, 'Inter', maxw, 66, 44, 600), col, acc, maxw))
    elif style == 'typewriter':
        f = F('SpecialElite', 64)
    elif style == 'moon':
        for l in lines: blocks.append(text_block(l, fit(l, 'CormorantItalic', maxw, 84, 56, 500, maxlines=3), col, acc, maxw, spacing=1.1))
    auth = text_block('— ' + author, F('Inter', 40, 300), (170, 170, 170), (170, 170, 170), maxw) if author else None
    hd = text_block(handle if ' ' in handle else '@' + handle, F('Inter', 30, 400), (120, 120, 120), (120, 120, 120), maxw)
    AR = lambda im: np.asarray(im, np.float32) / 255
    # layout
    gap = 36
    tot = sum(b.height for b in blocks) + gap * max(0, len(blocks) - 1)
    ybase = {'remember': H * .47, 'paper': H * .3 + 60, 'caps': H * .5 - tot / 2, 'chart': H * .16}.get(style, H * .46 - tot / 2)
    if style == 'paper': ybase = H * .46 - tot / 2
    ys = []; y = ybase
    for b in blocks: ys.append(y); y += b.height + gap
    blocks = [type('B', (), {'arr': AR(b), 'width': b.width, 'height': b.height}) for b in blocks]
    if auth is not None: auth = type('B', (), {'arr': AR(auth), 'width': auth.width, 'height': auth.height})
    hd = type('B', (), {'arr': AR(hd), 'width': hd.width, 'height': hd.height})
    if style == 'remember': hdr = type('B', (), {'arr': AR(hdr), 'width': hdr.width, 'height': hdr.height})
    # static bg
    bg = bg_for(style, rng, (ybase - 90, ybase + tot + 110))
    if style == 'oneword': smoke, vig = smoke_frames(rng)
    if style == 'chart': cim, pts = chart_img(rng)
    grains = [(rng.standard_normal((H // 2, W // 2)).astype(np.float32) * .025) for _ in range(6)]
    grains = [np.repeat(np.repeat(g, 2, 0), 2, 1)[..., None] for g in grains]
    tw_lines = None
    if style == 'typewriter':
        d0 = ImageDraw.Draw(Image.new('L', (1, 1)))
        tw_lines = [wrap(toks(l), f, maxw, d0) for l in lines]
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-ss', f'{mstart:.2f}', '-i', music, '-filter_complex', f'[1:a]afade=t=in:d=0.6,afade=t=out:st={T - 1.2:.2f}:d=1.2,volume=0.9[a]',
                          '-map', '0:v', '-map', '[a]', '-t', f'{T:.2f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-maxrate', '3M', '-bufsize', '6M', '-tune', 'grain', '-pix_fmt', 'yuv420p',
                          '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for fi in range(nf):
        tt = fi / FPS
        if style == 'oneword':
            ox, oy = int(200 + 120 * np.sin(tt * .15)), int(200 - tt * 12)
            s = smoke[oy:oy + H, ox:ox + W][..., None]
            fr = (s * np.array([1, 1, 1], np.float32)) * vig
        else:
            fr = bg.copy()
        fade_out = 1 - ease((tt - (T - .9)) / .9)
        if style == 'chart':
            k = int(min(1, tt / max(2.0, starts[-1] + per[-1])) * (len(pts) - 1)) + 1
            im = cim.copy(); d = ImageDraw.Draw(im)
            d.line([(0, 680), (W, 680)], fill=(60, 60, 60, 255), width=2)
            if k > 1: d.line(pts[:k], fill=(120, 170, 255, 255), width=6, joint='curve')
            if k > 44:
                d.ellipse([pts[44][0] - 18, pts[44][1] - 18, pts[44][0] + 18, pts[44][1] + 18], outline=(240, 240, 240, 255), width=4)
            paste(fr, im, 0, H * .45, fade_out)
        if style == 'remember':
            paste(fr, hdr.arr, (W - hdr.width) / 2, H * .33, ease(tt / .6) * fade_out)
        if style == 'typewriter':
            d = None; TY = int(H * .45 - 500); img = Image.new('RGBA', (W, 1000), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
            asc, de = f.getmetrics(); lh = int((asc + de) * 1.3)
            nrows = sum(len(r) for r in tw_lines) + len(tw_lines) - 1
            yy = 500 - nrows * lh / 2
            for li, rows in enumerate(tw_lines):
                shown = int(max(0, tt - starts[li]) / .055)
                for r in rows:
                    x = 100
                    for w, a in r:
                        if shown <= 0: break
                        part = w[:shown]; shown -= len(w) + 1
                        dr.text((x, yy), part, font=f, fill=acc if a else col)
                        x += dr.textlength(w + ' ', font=f)
                    yy += lh
                yy += lh
            if int(tt * 2) % 2 == 0: dr.rectangle([100, yy - lh + 10, 128, yy - lh + 64], fill=col)
            paste(fr, img, 0, TY, fade_out)
        for i, b in enumerate(blocks):
            st = starts[min(i, len(starts) - 1)] if style != 'oneword' else (0 if i == 0 else starts[min(i, len(starts) - 1)])
            a = ease((tt - st) / .7)
            if style == 'oneword' and i == 0:
                bb = b
                paste(fr, bb.arr, (W - bb.width) / 2, ys[i] - 30 * (1 - a), a * fade_out)
            elif style == 'paper':
                paste(fr, b.arr, 80, ys[i] + 20 * (1 - a), a * fade_out)
            elif style == 'remember':
                paste(fr, b.arr, 60, ys[i] + 20 * (1 - a), a * fade_out)
            else:
                paste(fr, b.arr, (W - b.width) / 2, ys[i] + 24 * (1 - a), a * fade_out)
        if auth is not None:
            ya = (ys[-1] + blocks[-1].height + 30) if blocks else H * .7
            paste(fr, auth.arr, (W - auth.width) / 2, ya, ease((tt - t - .2) / .8) * fade_out)
        paste(fr, hd.arr, (W - hd.width) / 2, H * .80, .55 * ease(tt / 1.0) * fade_out)
        fr = fr + grains[fi % 6] * (1.6 if style == 'paper' else 1)
        p.stdin.write((np.clip(fr, 0, 1) * 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()
    return T
