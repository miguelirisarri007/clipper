# -*- coding: utf-8 -*-
"""
Enquadramento automático:
  - acha a CÂMERA do streamer (rosto que aparece sempre no mesmo lugar + moldura parada)
  - escolhe a parte do JOGO com mais ação para os 70% de baixo
Tudo em coordenadas normalizadas (0-1) do vídeo original.
"""
import os
import subprocess
from pathlib import Path

import numpy as np

CAM_SHARE = 0.30   # câmera 30% / jogo 70%


def _cascade_path():
    import core
    for base in (core.HERE / "assets", Path(__file__).resolve().parent / "assets"):
        f = base / "haarcascade_frontalface_alt.xml"
        if f.exists():
            return str(f)
    return None


def _frames(src, times, w, h):
    """quadros em tons de cinza (h, w) nos tempos pedidos"""
    import core
    out = []
    for t in times:
        p = subprocess.run([core.ffmpeg_bin(), "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", str(src),
                            "-frames:v", "1", "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                           capture_output=True, creationflags=core.CREATE_NO_WINDOW)
        if len(p.stdout) == w * h:
            out.append(np.frombuffer(p.stdout, np.uint8).reshape(h, w))
    return out


def _motion(src, t0, t1, w, h, fps=4):
    """energia de movimento por pixel (média das diferenças entre quadros)"""
    import core
    p = subprocess.run([core.ffmpeg_bin(), "-v", "error", "-ss", f"{max(0, t0):.2f}", "-t", f"{max(1, t1 - t0):.2f}",
                        "-i", str(src), "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, creationflags=core.CREATE_NO_WINDOW)
    n = len(p.stdout) // (w * h)
    if n < 2:
        return None
    fr = np.frombuffer(p.stdout[: n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)
    return np.abs(np.diff(fr, axis=0)).mean(axis=0)


# ------------------------------------------------------------------ câmera
def _faces(frames):
    try:
        import cv2
    except Exception:
        return []
    path = _cascade_path()
    if not path:
        return []
    CC = getattr(cv2, "CascadeClassifier", None) or getattr(getattr(cv2, "objdetect", None), "CascadeClassifier", None)
    if CC is None:
        raise RuntimeError(f"OpenCV incompleto ({getattr(cv2, '__file__', '?')})")
    casc = CC(path)
    if casc.empty():
        return []
    found = []
    for i, g in enumerate(frames):
        H, W = g.shape
        eq = cv2.equalizeHist(g)
        for (x, y, w, h) in casc.detectMultiScale(eq, 1.1, 4, minSize=(max(20, W // 48), max(20, W // 48))):
            found.append((i, x / W, y / H, w / W, h / H))
    return found


def _cluster(faces, nframes):
    """rosto que aparece no MESMO lugar em boa parte dos quadros = câmera"""
    best = None
    for f in faces:
        cx, cy = f[1] + f[3] / 2, f[2] + f[4] / 2
        grp = [g for g in faces if abs(g[1] + g[3] / 2 - cx) < 0.05 and abs(g[2] + g[4] / 2 - cy) < 0.07]
        frames_hit = len({g[0] for g in grp})
        if not best or frames_hit > best[0]:
            best = (frames_hit, grp)
    if not best or best[0] < max(2, int(nframes * 0.25)):
        return None
    grp = best[1]
    med = np.median(np.array([g[1:] for g in grp]), axis=0)
    return {"x": float(med[0]), "y": float(med[1]), "w": float(med[2]), "h": float(med[3]),
            "hits": best[0], "total": nframes}


def _edge_maps(frames):
    """bordas que ficam PARADAS (moldura da câmera); o jogo mexe e some na mediana"""
    st = np.stack([f.astype(np.float32) for f in frames])
    gx = np.abs(np.diff(st, axis=2))
    gy = np.abs(np.diff(st, axis=1))
    return np.median(gx, axis=0), np.median(gy, axis=0)


def _find_box(face, frames):
    H, W = frames[0].shape
    fx0, fy0 = face["x"] * W, face["y"] * H
    fw, fh = face["w"] * W, face["h"] * H
    fcx, fcy = fx0 + fw / 2, fy0 + fh / 2
    ex, ey = _edge_maps(frames)
    thr_x = max(8.0, float(np.median(ex)) * 4)
    thr_y = max(8.0, float(np.median(ey)) * 4)
    # faixa que com certeza está dentro da câmera (em volta do rosto)
    r0, r1 = int(max(0, fy0 - fh * 1.2)), int(min(H - 1, fy0 + fh * 2.4))
    c0, c1 = int(max(0, fx0 - fw * 1.5)), int(min(W - 1, fx0 + fw * 2.5))
    # continuidade: em quantas linhas/colunas da faixa a borda aparece (moldura = linha inteira)
    colc = (ex[r0:r1] > thr_x).mean(axis=0)
    rowc = (ey[:, c0:c1] > thr_y).mean(axis=1)

    def pick(cont, lo, hi, toward):
        lo, hi = int(max(0, lo)), int(min(len(cont) - 1, hi))
        if hi <= lo:
            return None
        idx = np.arange(lo, hi + 1)
        good = idx[cont[lo:hi + 1] >= 0.6]
        if not len(good):
            return None
        # a moldura é a linha contínua MAIS PRÓXIMA do rosto (evita pegar coisas do jogo lá fora)
        return int(good.max() if toward == "max" else good.min())

    L = pick(colc, fx0 - fw * 7, fx0 - fw * 0.4, "max")
    R = pick(colc, fx0 + fw * 1.4, fx0 + fw * 8, "min")
    T = pick(rowc, fy0 - fh * 4, fy0 - fh * 0.3, "max")
    B = pick(rowc, fy0 + fh * 1.3, fy0 + fh * 7, "min")
    if L is None:
        L = 0 if fx0 - fw * 3 <= 0 else fcx - fw * 2.2
    else:
        L += 1
    if R is None:
        R = W - 1 if fx0 + fw * 4 >= W else fcx + fw * 2.2
    if T is None:
        T = 0 if fy0 - fh * 2 <= 0 else fcy - fh * 1.6
    else:
        T += 1
    if B is None:
        B = H - 1 if fy0 + fh * 3.5 >= H else fcy + fh * 2.0
    L, R, T, B = max(0, L), min(W - 1, R), max(0, T), min(H - 1, B)
    return [L / W, T / H, (R - L) / W, (B - T) / H]


def _find_box_still(face, frames):
    """região que quase não muda entre quadros distantes (quarto do streamer) em volta do rosto"""
    import cv2
    w, h = 240, 135
    st = np.stack([cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) for f in frames])
    sd = st.std(axis=0)
    thr = float(np.clip(np.median(sd) * 0.5, 8, 24))
    mask = (sd < thr).astype(np.uint8)
    fw, fh = max(3, int(face["w"] * w)), max(3, int(face["h"] * h))
    fcx = int((face["x"] + face["w"] / 2) * w)
    fcy = int((face["y"] + face["h"] / 2) * h)
    # a pessoa se mexe: preenche o rosto/corpo e fecha buracos
    cv2.rectangle(mask, (fcx - fw, fcy - fh), (fcx + fw, min(h - 1, fcy + fh * 3)), 1, -1)
    k = max(3, int(max(fw, fh) * 1.2)) | 1
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    lid = lab[min(h - 1, fcy), min(w - 1, fcx)]
    if lid == 0:
        return None
    x, y, bw, bh = stats[lid][:4]
    box = [x / w, y / h, bw / w, bh / h]
    area = box[2] * box[3]
    if area > 0.45 or area < 0.01 or median_ok(sd) is False:
        return None
    return box


def _snap_to_frame_lines(box, face, frames, min_cont=0.75):
    """moldura da câmera = linha contínua; ajusta cada lado até a linha mais externa dentro da caixa"""
    H, W = frames[0].shape
    ex, ey = _edge_maps(frames)
    x0, y0, x1, y1 = box[0] * W, box[1] * H, (box[0] + box[2]) * W, (box[1] + box[3]) * H
    fx0, fy0 = face["x"] * W, face["y"] * H
    fx1, fy1 = fx0 + face["w"] * W, fy0 + face["h"] * H
    tx = max(8.0, float(np.median(ex)) * 4)
    ty = max(8.0, float(np.median(ey)) * 4)
    colc = (ex[int(y0):int(y1)] > tx).mean(axis=0)
    rowc = (ey[:, int(x0):int(x1)] > ty).mean(axis=1)

    def outer(cont, a, b, far_is_low):
        idx = [i for i in range(int(a), int(b)) if 0 <= i < len(cont) and cont[i] >= min_cont]
        if not idx:
            return None
        return min(idx) if far_is_low else max(idx)
    L = outer(colc, x0 + 2, fx0 - 2, True)
    R = outer(colc, fx1 + 2, x1 - 2, False)
    T = outer(rowc, y0 + 2, fy0 - 2, True)
    B = outer(rowc, fy1 + 2, y1 - 2, False)
    if L is not None:
        x0 = L + 1
    if R is not None:
        x1 = R
    if T is not None:
        y0 = T + 1
    if B is not None:
        y1 = B
    return [x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H]


def _trim_to_webcam_shape(box, face, frames, vw, vh):
    """se a região parada ficou larga/alta demais, corta na moldura que deixa formato de webcam"""
    H, W = frames[0].shape
    ex, ey = _edge_maps(frames)
    x, y, w, h = box
    aspect = (w * vw) / max(1e-6, h * vh)
    shapes = (4 / 3, 16 / 9)

    def lines(prof_cont, lo, hi):
        lo, hi = int(max(0, lo)), int(min(len(prof_cont) - 1, hi))
        return [i for i in range(lo, hi + 1) if prof_cont[i] >= 0.6]

    fx0, fx1 = face["x"], face["x"] + face["w"]
    fy0, fy1 = face["y"], face["y"] + face["h"]
    if aspect > 2.0:
        rows = ey.shape[0]
        r0, r1 = int(y * H), int((y + h) * H)
        cont = (ex[r0:r1] > max(8.0, float(np.median(ex)) * 4)).mean(axis=0)
        cands = []
        for c in lines(cont, (fx1 + 0.01) * W, (x + w) * W):      # lado direito
            cands.append((x, (c + 1) / W - x))
        for c in lines(cont, x * W, (fx0 - 0.01) * W):            # lado esquerdo
            cands.append(((c + 1) / W, x + w - (c + 1) / W))
        best = None
        for nx, nw in cands:
            a = (nw * vw) / (h * vh)
            err = min(abs(np.log(a / s)) for s in shapes)
            if best is None or err < best[0]:
                best = (err, nx, nw)
        if best and best[0] < 0.25:
            x, w = best[1], best[2]
    elif aspect < 0.9:
        c0, c1 = int(x * W), int((x + w) * W)
        cont = (ey[:, c0:c1] > max(8.0, float(np.median(ey)) * 4)).mean(axis=1)
        cands = [(y, (r + 1) / H - y) for r in lines(cont, (fy1 + 0.02) * H, (y + h) * H)]
        cands += [((r + 1) / H, y + h - (r + 1) / H) for r in lines(cont, y * H, (fy0 - 0.02) * H)]
        best = None
        for ny, nh in cands:
            a = (w * vw) / (nh * vh)
            err = min(abs(np.log(a / s)) for s in shapes)
            if best is None or err < best[0]:
                best = (err, ny, nh)
        if best and best[0] < 0.25:
            y, h = best[1], best[2]
    return [x, y, w, h]


def median_ok(sd):
    """jogo parado (menu/pausa): não dá para separar câmera e jogo pelo movimento"""
    return float(np.median(sd)) > 12


def _fit_aspect_around_face(box, face, target_aspect, vw, vh):
    """recorta a caixa da câmera na proporção final, mantendo o rosto bem posicionado"""
    x, y, w, h = box[0] * vw, box[1] * vh, box[2] * vw, box[3] * vh
    fcx = (face["x"] + face["w"] / 2) * vw
    fcy = (face["y"] + face["h"] / 2) * vh
    if w / h > target_aspect:          # caixa larga demais: corta laterais centrando no rosto
        nw = h * target_aspect
        nx = min(max(fcx - nw / 2, x), x + w - nw)
        x, w = nx, nw
    else:                              # alta demais: corta em cima/embaixo (rosto um pouco acima do meio)
        nh = w / target_aspect
        ny = min(max(fcy - nh * 0.45, y), y + h - nh)
        y, h = ny, nh
    return [round(x / vw, 4), round(y / vh, 4), round(w / vw, 4), round(h / vh, 4)]


def detect_camera(segments, log=lambda s: None, out_w=1080, out_h=1920, split=CAM_SHARE):
    """segments: lista de (arquivo, t_inicio, t_fim). Retorna retângulo da câmera ou None."""
    import core
    times = []
    segs = segments[:8]
    per = max(3, -(-16 // max(1, len(segs))))       # ~16 quadros no total
    for src, a, b in segs:
        for k in range(per):
            times.append((src, a + (b - a) * (k + 0.5) / per))
    W, H = 960, 540
    frames = []
    for src, t in times:
        frames += _frames(src, [t], W, H)
    if len(frames) < 3:
        return None
    face = _cluster(_faces(frames), len(frames))
    if not face:
        log("   câmera: nenhum rosto fixo encontrado (vou usar o jogo também em cima).")
        return None
    if face["h"] > 0.30 and 0.25 < face["x"] + face["w"] / 2 < 0.75:
        log("   câmera ocupa a tela toda nesse vídeo; usando o vídeo inteiro.")
        return None
    info = core.probe(segments[0][0])
    vw, vh = info["width"] or 1920, info["height"] or 1080
    box = None
    try:
        box = _find_box_still(face, frames)
        if box:
            box = _snap_to_frame_lines(box, face, frames)
            box = _trim_to_webcam_shape(box, face, frames, vw, vh)
    except Exception:
        box = None
    if box is None:
        box = _find_box(face, frames)
    cam = _fit_aspect_around_face(box, face, out_w / (out_h * split), vw, vh)
    log(f"   câmera encontrada (rosto em {face['hits']}/{face['total']} quadros): "
        f"x={cam[0]:.2f} y={cam[1]:.2f} l={cam[2]:.2f} a={cam[3]:.2f}")
    return cam


# ------------------------------------------------------------------ jogo
def detect_game(src, t0, t1, cam=None, vw=1920, vh=1080, out_w=1080, out_h=1920, split=CAM_SHARE):
    """parte do jogo com mais ação (recorte fixo por corte), com preferência pelo centro"""
    w, h = 320, 180
    m = _motion(src, t0, t1, w, h)
    game_h = out_h * (1 - split)
    target = out_w / game_h                         # proporção da área do jogo (largura/altura)
    crop_w = min(1.0, (vh * target) / vw)           # largura relativa usando a altura toda
    if m is None or crop_w >= 0.999:
        return None
    if cam:
        x0, y0, cw, ch = cam
        m[int(y0 * h):int((y0 + ch) * h) + 1, int(x0 * w):int((x0 + cw) * w) + 1] = 0
    m[:, :2] = 0
    m[:, -2:] = 0
    col = m.mean(axis=0)
    cw_px = max(2, int(round(crop_w * w)))
    csum = np.concatenate([[0], np.cumsum(col)])
    win = (csum[cw_px:] - csum[:-cw_px])            # energia de cada posição
    if win.max() <= 1e-6:
        return None
    xs = np.arange(len(win))
    centers = (xs + cw_px / 2) / w
    prior = np.exp(-((centers - 0.5) / 0.28) ** 2)
    pen = np.zeros(len(win))
    if cam and cam[3] > 0.12:                        # não mostrar a webcam de novo dentro do jogo
        cx0, cx1 = cam[0] - 0.01, cam[0] + cam[2] + 0.01
        left, right = xs / w, (xs + cw_px) / w
        overlap = np.clip(np.minimum(right, cx1) - np.maximum(left, cx0), 0, None) / max(1e-6, crop_w)
        pen = np.where(overlap > 0, 5.0, 0.0) if (overlap <= 0).any() else overlap * 0.8
    score = 0.55 * (win / win.max()) + 0.45 * prior - pen
    x = int(np.argmax(score)) / w
    # só sai do centro se a ação estiver claramente em outro lugar (e se o centro não mostrar a webcam)
    center_x = (1 - crop_w) / 2
    ci = int(round(center_x * w))
    if abs(x - center_x) < 0.04 and ci < len(pen) and pen[ci] == 0:
        x = center_x
    return [round(x, 4), 0.0, round(crop_w, 4), 1.0]
