// Minimal 3x3 / vector math mirroring python/gesture_os/rotations.py (row-major).
export type Vec3 = [number, number, number];
export type Mat3 = [Vec3, Vec3, Vec3];

export const I3 = (): Mat3 => [[1, 0, 0], [0, 1, 0], [0, 0, 1]];

export function rot(axis: "x" | "y" | "z", a: number): Mat3 {
  const c = Math.cos(a), s = Math.sin(a);
  if (axis === "x") return [[1, 0, 0], [0, c, -s], [0, s, c]];
  if (axis === "y") return [[c, 0, s], [0, 1, 0], [-s, 0, c]];
  return [[c, -s, 0], [s, c, 0], [0, 0, 1]];
}

export function matmul(A: Mat3, B: Mat3): Mat3 {
  const C = I3();
  for (let i = 0; i < 3; i++)
    for (let j = 0; j < 3; j++) C[i][j] = A[i][0] * B[0][j] + A[i][1] * B[1][j] + A[i][2] * B[2][j];
  return C;
}

export const matvec = (A: Mat3, v: Vec3): Vec3 => [
  A[0][0] * v[0] + A[0][1] * v[1] + A[0][2] * v[2],
  A[1][0] * v[0] + A[1][1] * v[1] + A[1][2] * v[2],
  A[2][0] * v[0] + A[2][1] * v[1] + A[2][2] * v[2],
];
export const add = (a: Vec3, b: Vec3): Vec3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const scale = (a: Vec3, s: number): Vec3 => [a[0] * s, a[1] * s, a[2] * s];
export const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const norm = (a: Vec3) => Math.hypot(a[0], a[1], a[2]);
export const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

/** Columns (x, y, z): y = rest_y, z = Gram-Schmidt(z_hint), x = y × z. */
export function basisFrom(restY: number[], zHint: number[]): Mat3 {
  let y = restY as Vec3;
  y = scale(y, 1 / norm(y));
  let z = sub(zHint as Vec3, scale(y, dot(zHint as Vec3, y)));
  z = scale(z, 1 / norm(z));
  const x = cross(y, z);
  return [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]];
}

export function quatToMatrix(q: number[]): Mat3 {
  const n = Math.hypot(q[0], q[1], q[2], q[3]);
  const [w, x, y, z] = q.map((v) => v / n);
  return [
    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
  ];
}

export const MIRROR_X: Mat3 = [[-1, 0, 0], [0, 1, 0], [0, 0, 1]];
