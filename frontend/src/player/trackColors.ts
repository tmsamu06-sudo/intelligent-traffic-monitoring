// RGB equivalents of ai/tracker/visualization.py's BGR palette.
const palette = ['#e6194b', '#3cb44b', '#ffe119', '#4363d8', '#f58231', '#911eb4',
  '#42d4f4', '#f032e6', '#d2f53c', '#fabed4', '#008080', '#aa6324']

export function trackColor(id: number | null) {
  return id == null ? '#b4b4b4' : palette[id % palette.length]
}
