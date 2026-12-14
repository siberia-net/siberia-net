"""List top-level JSX sections of AgroPage (analysis helper)."""

from __future__ import annotations

import re
from pathlib import Path

path = Path('frontend/src/components/AgroPage.tsx')
lines = path.read_text(encoding='utf-8').splitlines()
starts = [i for i, line in enumerate(lines) if re.match(r'^        <section\b', line)]
ends = [i for i, line in enumerate(lines) if re.match(r'^        </section>$', line)]
print('starts', len(starts), 'ends', len(ends))
for start in starts:
    end = next((e for e in ends if e > start), None)
    head = ' '.join(line.strip() for line in lines[start:start + 3])
    ident = re.search(r'id="([^"]+)"', head)
    aria = re.search(r'aria-labelledby="([^"]+)"', head)
    print(start + 1, '->', (end + 1) if end is not None else None, ident.group(1) if ident else '', aria.group(1) if aria else '')
print('tail:', lines[-1])
print('closing main at', [i + 1 for i, line in enumerate(lines) if line.strip() == '</main>'])
