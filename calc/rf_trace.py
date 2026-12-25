"""50 ohm antenna trace width, worked out two ways.

1. Closed form for a grounded coplanar line (elliptic integrals). It ignores copper thickness and
   assumes no field crosses the plane of the slots, so it is a rough check.
2. A 2D finite difference solve of Laplace's equation that includes copper thickness.
Stackup: JLCPCB JLC04161H-7628 (0.2104 mm prepreg, Dk 4.4, 0.035 mm outer copper), read from jlcpcb.com/impedance.
"""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from scipy.special import ellipk

H, ER, T = 0.2104, 4.4, 0.035   # mm, relative permittivity, mm
GAP = 0.30                      # mm, trace to ground copper on the same layer
WIDTH = 0.34                    # mm, used on the board
C0, EPS0 = 2.998e8, 8.854e-12


def closed_form(w, s=GAP, h=H, er=ER):
    ratio = lambda k: ellipk(k * k) / ellipk(1 - k * k)
    k0 = w / (w + 2 * s)
    k1 = np.tanh(np.pi * w / (4 * h)) / np.tanh(np.pi * (w + 2 * s) / (4 * h))
    air, sub = ratio(k0), ratio(k1)
    eeff = (air + er * sub) / (air + sub)
    return 60 * np.pi / np.sqrt(eeff) / (air + sub), eeff


def capacitance(w, s, h, t, er, n, top=1.8):
    """Capacitance per metre on a uniform grid with n cells across the prepreg and a grounded box `top` mm high."""
    d = h / n
    nx, ny = int(1.6 / d), round(top / d) + 1
    nt, half, edge = round(t / d), round(w / 2 / d), round((w / 2 + s) / d)
    X, J = np.meshgrid(np.arange(nx), np.arange(ny))        # X = 0 is the centre of the trace (mirror line)
    layer = (J >= n) & (J <= n + nt)
    trace = layer & (X <= half)
    ground = (J == 0) | (layer & (X >= edge)) | (J == ny - 1) | (X == nx - 1)
    fixed = trace | ground
    eps_cell = np.where(np.arange(ny - 1) < n, er, 1.0)     # permittivity between row j and j+1
    idx = np.arange(nx * ny).reshape(ny, nx)
    rows, cols, vals = [], [], []

    def link(a, b, g):
        for p, q in ((a, b), (b, a)):
            rows.extend([p, p]); cols.extend([p, q]); vals.extend([g, -g])

    gh = np.empty(ny)
    gh[1:-1] = (eps_cell[:-1] + eps_cell[1:]) / 2
    gh[0], gh[-1] = eps_cell[0] / 2, eps_cell[-1] / 2
    link(idx[:, :-1], idx[:, 1:], np.repeat(gh[:, None], nx - 1, 1))
    gv = np.repeat(eps_cell[:, None], nx, 1)
    gv[:, 0] /= 2                                # half a cell belongs to this side of the mirror
    link(idx[:-1], idx[1:], gv)
    G = sp.csr_matrix((np.concatenate([v.ravel() for v in vals]),
                       (np.concatenate([r.ravel() for r in rows]), np.concatenate([c.ravel() for c in cols]))))
    v = np.where(trace, 1.0, 0.0).ravel()
    free = ~fixed.ravel()
    v[free] = spsolve(G[free][:, free], -G[free][:, ~free] @ v[~free])
    return 2 * EPS0 * float((G @ v)[trace.ravel()].sum())


def field_solver(w, s=GAP, h=H, t=T, er=ER, n=42):
    c, c_air = capacitance(w, s, h, t, er, n), capacitance(w, s, h, t, 1.0, n)
    return 1 / (C0 * np.sqrt(c * c_air)), c / c_air


def main():
    print("Antenna trace, grounded coplanar, gap %.2f mm, prepreg %.4f mm, Dk %.1f" % (GAP, H, ER))
    print("width mm   closed form ohm   field solver ohm")
    for w in (0.28, 0.31, 0.34, 0.37, 0.40):
        print("  %.2f        %5.1f             %5.1f" % (w, closed_form(w)[0], field_solver(w)[0]))
    z, e = field_solver(WIDTH)
    print("chosen %.2f mm: %.1f ohm, effective Dk %.2f, wavelength at 915 MHz %.0f mm"
          % (WIDTH, z, e, C0 / 915e6 / np.sqrt(e) * 1e3))
    for er in (4.2, 4.6):
        print("  if Dk is %.1f: %.1f ohm" % (er, field_solver(WIDTH, er=er)[0]))
    g = abs(z - 50) / (z + 50)
    print("  mismatch against 50 ohm: return loss %.0f dB" % (-20 * np.log10(max(g, 1e-4))))
    return z


if __name__ == "__main__":
    main()
