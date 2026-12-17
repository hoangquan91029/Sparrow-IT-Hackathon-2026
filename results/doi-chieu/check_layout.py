"""Bộ chấm lại độc lập (independent checker) cho output Giác đủ bộ, IT Hackathon 2026.

Kiểm tra theo luật trong Đề thi:
  - bản sao cứng: mỗi mảnh nộp phải là phép xoay + dời của mảnh gốc, lệch tối đa eps = 1e-6 mm;
  - mọi mảnh nằm trong [-eps, L+eps] x [-eps, W+eps];
  - khoảng cách giữa hai mảnh bất kỳ >= 1 - eps mm;
  - mỗi set_id đủ mọi loại mảnh, đúng quantity. Chỉ một lỗi là n = 0.
Cách dùng: python3 check_layout.py <thư mục input> <thư mục chứa nghiệm cần chấm> <file báo cáo .json ghi ra>
"""
import glob, json, math, os, sys
from collections import Counter
import numpy as np

EPS, GAP, MARGIN = 1e-6, 1.0, 3.0   # MARGIN: chỉ đo chính xác các cặp có hộp bao cách nhau < 3 mm


def signed_area(v):
    x, y = v[:, 0], v[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def rigid_fit(P, Q):
    """Phép xoay + dời khớp nhất từ P sang Q (trung bình đỉnh + phép quay số phức, như checker BTC mô tả)."""
    zp, zq = P[:, 0] + 1j * P[:, 1], Q[:, 0] + 1j * Q[:, 1]
    cp, cq = zp.mean(), zq.mean()
    r = np.sum(np.conj(zp - cp) * (zq - cq))
    r = r / abs(r)
    zf = cq + r * (zp - cp)
    return np.c_[zf.real, zf.imag], float(np.max(np.abs(zf - zq)))


def point_seg(pts, A, B):
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-300)
    t = np.clip(((pts[:, None, :] - A[None]) * AB[None]).sum(-1) / L2[None], 0, 1)
    proj = A[None] + t[..., None] * AB[None]
    return float(np.sqrt(((pts[:, None, :] - proj) ** 2).sum(-1)).min())


def segments_cross(A1, B1, A2, B2):
    def orient(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    a1, b1, a2, b2 = A1[:, None], B1[:, None], A2[None], B2[None]
    d1, d2, d3, d4 = orient(a2, b2, a1), orient(a2, b2, b1), orient(a1, b1, a2), orient(a1, b1, b2)
    return bool(np.any((d1 * d2 < 0) & (d3 * d4 < 0)))


def point_inside(pt, poly):
    x, y = pt
    xi, yi = poly[:, 0], poly[:, 1]
    xj, yj = np.roll(xi, 1), np.roll(yi, 1)
    hit = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-300) + xi)
    return bool(np.sum(hit) % 2)


def poly_distance(A, B):
    """Khoảng cách Euclid nhỏ nhất giữa hai đa giác đơn (0 nếu cắt nhau hoặc nằm trong nhau)."""
    a1, b1, a2, b2 = A, np.roll(A, -1, 0), B, np.roll(B, -1, 0)
    if segments_cross(a1, b1, a2, b2) or point_inside(A[0], B) or point_inside(B[0], A):
        return 0.0
    return min(point_seg(A, a2, b2), point_seg(B, a1, b1))


def check(input_path, output_path):
    data, result = json.load(open(input_path)), json.load(open(output_path))
    L, W = data['L'], data['W']
    by_id = {p['id']: p for p in data['pieces']}
    errors, shapes, sets, max_dev = [], [], {}, 0.0
    for i, pl in enumerate(result.get('placements', [])):
        p = by_id.get(pl.get('piece_id'))
        if p is None:
            errors.append(f'#{i}: piece_id lạ'); continue
        sets.setdefault(pl['set_id'], Counter())[p['id']] += 1
        if 'radius' in p:
            errors.append('có hình tròn: bộ chấm này chưa hỗ trợ'); continue
        P, Q = np.array(p['vertices'], float), np.array(pl['vertices'], float)
        if P.shape != Q.shape:
            errors.append(f'#{i}: sai số đỉnh'); continue
        F, dev = rigid_fit(P, Q)
        max_dev = max(max_dev, dev)
        if dev > EPS:
            errors.append(f'#{i}: không phải bản sao cứng (lệch {dev:.2e} mm)')
        if signed_area(Q) * signed_area(P) < 0:
            errors.append(f'#{i}: bị lật')
        if F[:, 0].min() < -EPS or F[:, 0].max() > L + EPS or F[:, 1].min() < -EPS or F[:, 1].max() > W + EPS:
            errors.append(f'#{i}: ra ngoài vải')
        shapes.append(F)
    need = Counter({p['id']: p['quantity'] for p in data['pieces']})
    for sid, cnt in sets.items():
        if cnt != need:
            errors.append(f'bộ {sid}: thiếu hoặc thừa mảnh')
    box = np.array([[s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max()] for s in shapes])
    min_gap, pairs = math.inf, 0
    for i in range(len(shapes)):
        near = np.where((box[i + 1:, 0] < box[i, 2] + MARGIN) & (box[i + 1:, 2] > box[i, 0] - MARGIN) &
                        (box[i + 1:, 1] < box[i, 3] + MARGIN) & (box[i + 1:, 3] > box[i, 1] - MARGIN))[0] + i + 1
        for j in near:
            pairs += 1
            g = poly_distance(shapes[i], shapes[j])
            min_gap = min(min_gap, g)
            if g < GAP - EPS:
                errors.append(f'mảnh #{i} và #{j}: khe {g:.6f} mm < 1 mm')
    a_set = sum(p['quantity'] * abs(signed_area(np.array(p['vertices'], float))) for p in data['pieces'])
    n = len(sets) if not errors else 0
    return {'valid': not errors, 'n': n, 'bound': int(L * W // a_set), 'WA_mm2': L * W - n * a_set,
            'utilization': n * a_set / (L * W), 'min_gap_mm': min_gap, 'max_vertex_dev_mm': max_dev,
            'pieces': len(shapes), 'pairs_measured': pairs, 'errors': errors[:5]}


if __name__ == '__main__':
    in_dir, out_dir, save = sys.argv[1:4]
    report = {}
    for f in sorted(glob.glob(os.path.join(out_dir, 'set_*.json'))):
        name = os.path.basename(f)
        r = report[name] = check(os.path.join(in_dir, name), f)
        print(name, r['valid'], r['n'], r['bound'], f"{r['utilization']:.4f}", f"{r['min_gap_mm']:.6f}",
              f"{r['max_vertex_dev_mm']:.1e}", r['errors'])
    json.dump(report, open(save, 'w'), indent=1, ensure_ascii=False)
