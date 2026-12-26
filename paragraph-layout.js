// Use the browser's shaped XSF units. No text nodes, line breaks or selection
// offsets are changed when the column width or an image changes.
function layoutUnits(block) {
    return [...block.querySelectorAll(
        '.xsf-word:not(.is-long), .is-long .xsf-angle, ' +
        ':is(.xsf-syllable, .md-syntax.is-editing, .md-image-draft, ' +
        '.md-image:not(.is-ready) .md-image-source):not(.xsf-word:not(.is-long) *, .xsf-angle *, .md-prefix)'
    )];
}

function clearGaps(block) {
    for (const unit of block.querySelectorAll('[data-wrap-gap]')) {
        unit.style.removeProperty('left');
        delete unit.dataset.wrapGap;
    }
}

// Relative offsets keep the same shaping run across syllables. Margins
// would break the font's kerning and cancel the active XSF modifier.
function justifySyllables(units, extra, offset = 0) {
    if (extra < .05 && !offset) return false;
    const breaks = units.slice(1).filter((unit, i) =>
        !unit.matches('.md-syntax') && !units[i].matches('.md-syntax') &&
        !unit.previousSibling?.classList?.contains('xsf-reset'));
    const words = breaks.filter(unit => unit.previousSibling?.classList?.contains('xsf-space'));
    // Avoid a single huge word gap when balancing a short column.
    const targets = new Set(words.length && extra <= 32 * words.length ? words : breaks);
    const step = targets.size ? Math.max(0, extra) / targets.size : 0;
    let shift = offset;
    for (const unit of units) {
        if (targets.has(unit)) shift += step;
        if (!shift) continue;
        unit.dataset.wrapGap = '';
        unit.style.left = shift + 'px';
        for (let prev = unit.previousSibling; prev?.matches?.('.xsf-space, .xsf-reset'); prev = prev.previousSibling) {
            prev.dataset.wrapGap = '';
            prev.style.left = shift + 'px';
        }
    }
    return !!step;
}

function layoutParagraph(block) {
    const markers = block.querySelectorAll('.md-image.is-ready:not(:has(.is-editing))');
    const set = (key, n) => block.style.setProperty('--wrap-' + key, n + 'px');
    clearGaps(block);
    block.classList.remove('wrap-image', 'wrap-manual', 'wrap-many');
    block.style.removeProperty('--wrap-shape');
    for (const word of block.querySelectorAll('.is-long')) word.classList.remove('is-long');
    const bounds = block.getBoundingClientRect();
    const style = getComputedStyle(block);
    const padding = parseFloat(style.paddingLeft);
    const left = bounds.left + parseFloat(style.borderLeftWidth) + padding;
    const right = bounds.right - parseFloat(style.borderRightWidth) - parseFloat(style.paddingRight);
    const width = right - left;
    const lineHeight = parseFloat(style.lineHeight);
    const gap = Math.min(20, width * .04);
    const centered = block.classList.contains('line-center');
    const beside = (rect, y) => y >= rect.top && y < rect.bottom;
    const middle = rect => (rect.top + rect.bottom) / 2;
    if (width <= 0) return;

    // Measure the shaped, unbroken words against the full content column.
    // Neither the current line remainder nor a frame can lower this limit.
    const candidates = block.querySelectorAll('.xsf-word, .md-image-draft, .md-image-source.is-editing, ' +
        '.md-image:not(.is-ready) .md-image-source');
    const oversized = [...candidates].filter(word => word.getBoundingClientRect().width > width);
    for (const word of oversized) word.classList.add('is-long');
    const units = layoutUnits(block);
    if (!units.length) return;

    // Reserve a strip at the right of each affected line. Its width is the
    // distance the second half must move to clear the centered frame. The
    // browser still chooses the line breaks and keeps the original text.
    const starts = new Set();
    function wrapCenter(frame, steps) {
        const firstEnd = frame.left - gap, secondStart = frame.right + gap;
        let lastY = -Infinity;
        for (const unit of units) {
            const r = unit.getBoundingClientRect();
            const y = middle(r);
            if (y >= frame.bottom) break;
            if (y < frame.top || y - lastY < r.height/2 || r.right <= firstEnd) continue;
            if (r.width > right - secondStart || r.left <= left) return false;
            const x = width - (secondStart - r.left);
            const top = y - bounds.top - 2, bottom = top + 4;
            steps.push('100% '+top+'px', x+'px '+top+'px', x+'px '+bottom+'px', '100% '+bottom+'px');
            block.style.setProperty('--wrap-shape', 'polygon(' + steps.join(',') + ')');
            if (Math.abs(middle(unit.getBoundingClientRect()) - y) > 1) return false;
            starts.add(unit);
            lastY = y;
        }
        return true;
    }

    const lastY = () => middle(units.at(-1).getBoundingClientRect()) - bounds.top;
    let center = null, balanceUntil = -Infinity;
    const many = markers.length > 1 && [...markers].some(m => m.hasAttribute('data-from-end'));
    if (markers.length === 1 || many) {
        set('column', width);
        set('width', 0);
        set('end', 0);
        block.classList.add('wrap-image');
    }
    if (many) {
        block.classList.add('wrap-many', 'wrap-manual');
        block.style.setProperty('--wrap-side', 'right');
        const plates = [...markers].map(marker => {
            const {width: w, height} = marker.getBoundingClientRect();
            const side = marker.dataset.side;
            const x = side === 'left' ? 0 : (width-w) / (side === 'center' ? 2 : 1);
            marker.style.setProperty('--plate-left', padding + x + 'px');
            return {marker, side, x, w, lines: Math.ceil((height-.05)/lineHeight)};
        });
        const natural = Math.floor(lastY()/lineHeight) + 1;
        const max = plates.reduce((n, p) => n + p.lines, natural);
        set('width', width);
        firstFit(natural, max, total => {
            const bands = layoutPlates(plates, total, width, gap, lineHeight);
            set('end', bands.end);
            block.style.setProperty('--wrap-shape', bands.shape);
            return lastY() < total * lineHeight;
        });
    }
    if (markers.length === 1) {
        const marker = markers[0];
        const side = marker.dataset.side;
        const rect = marker.getBoundingClientRect();
        const room = width - rect.width;
        set('left', padding + (side === 'center' ? room/2 : side === 'right' ? room : 0));
        block.style.setProperty('--wrap-side', side === 'left' ? 'left' : 'right');
        function place(lines, reserve = 0) {
            const start = lines * lineHeight;
            set('start', start);
            set('end', start + rect.height);
            if (!reserve && side !== 'center') {
                block.classList.remove('wrap-manual');
                block.style.removeProperty('--wrap-shape');
                set('width', Math.min(width, rect.width + gap));
                return;
            }
            center = null;
            starts.clear();
            block.classList.toggle('wrap-manual', !centered);
            set('width', width);
            const steps = [];
            const strip = (amount, top, bottom) => {
                const edge = side === 'left' ? 0 : width;
                const x = side === 'left' ? amount : width - amount;
                steps.push(edge+'px '+top+'px', x+'px '+top+'px', x+'px '+bottom+'px', edge+'px '+bottom+'px');
                block.style.setProperty('--wrap-shape', 'polygon(' + steps.join(',') + ')');
            };
            const frame = marker.getBoundingClientRect();
            balanceUntil = reserve ? frame.top : -Infinity;
            block.style.setProperty('--wrap-shape', 'inset(0 0 0 100%)');
            if (reserve) strip(reserve, 0, start - 2);
            if (side !== 'center') {
                strip(Math.min(width, rect.width + gap), start + 2, start + rect.height - 2);
            } else if (!centered && room/2 > gap && wrapCenter(frame, steps)) {
                center = frame;
            } else {
                block.style.removeProperty('--wrap-shape');
                block.classList.remove('wrap-manual');
            }
        }
        if (marker.dataset.fromEnd === undefined) {
            place(parseFloat(marker.style.getPropertyValue('--offset')) || 0);
        } else {
            // The frame itself changes the line count. Find the earliest
            // start leaving at most N complete text lines below its bottom.
            const after = Number(marker.dataset.fromEnd);
            const lo = firstFit(0, Math.floor(lastY() / lineHeight) + 1, lines => {
                place(lines);
                return lastY() < (lines + after) * lineHeight + rect.height;
            });
            // A whole row above the frame can hold several narrow rows
            // beside it. When that jump leaves the bottom empty, rebreak
            // the preceding lines with the smallest possible reduction.
            const bottom = (lo + after) * lineHeight + rect.height;
            if (lo && !centered && (side !== 'center' || center) &&
                room > gap && lastY() < bottom - lineHeight) {
                let min = 1, max = Math.floor(width / 3), best = 0;
                while (min <= max) {
                    const reserve = Math.floor((min + max) / 2);
                    place(lo, reserve);
                    const y = lastY();
                    if (y < bottom - lineHeight) min = reserve + 1;
                    else {
                        if (y < bottom) best = reserve;
                        max = reserve - 1;
                    }
                }
                place(lo, best);
            }
        }
    }
    if (centered && !many) return;

    const frames = Array.from(markers, marker => marker.getBoundingClientRect());
    const rows = [];
    for (const unit of units) {
        // Chrome may return a separate rect per nested syllable even on
        // one line. Only a visible image reference can span several lines.
        const rects = unit.matches('.md-syntax') ? unit.getClientRects() : [unit.getBoundingClientRect()];
        for (const r of rects) {
            const y = middle(r);
            if (!rows.length || y - rows.at(-1).y > r.height / 2) rows.push({y, cells: []});
            rows.at(-1).cells.push({unit, r});
        }
    }

    // Preserve native justification where it already fills the line.
    function fill(cells, edge, offset = 0) {
        // A single indivisible syllable cannot be justified. Keep the
        // gutter at the frame rather than stretching or splitting the glyph.
        if (cells.length === 1 && edge > left && edge < right && cells[0].r.left <= left + .05)
            offset = Math.max(0, edge - cells[0].r.right);
        const extra = edge - cells.at(-1).r.right - offset;
        justifySyllables(cells.map(c => c.unit), extra, offset);
    }

    for (const [i, {y, cells}] of rows.entries()) {
        const continuing = i + 1 < rows.length;
        if (center && beside(center, y)) {
            const split = cells.findIndex(c => starts.has(c.unit));
            if (split < 1) continue;
            fill(cells.slice(0, split), center.left - gap);
            const shift = center.right + gap - cells[split].r.left;
            fill(cells.slice(split), continuing ? right : 0, shift);
        } else if (continuing || many) {
            let start = left;
            let edge = right;
            for (const frame of frames) {
                if (!beside(frame, y)) continue;
                if (many && frame.left <= left + .05) start = frame.right + gap;
                else if (frame.left >= cells.at(-1).r.right)
                    edge = Math.min(edge, frame.left - gap);
            }
            let offset = many || y < balanceUntil ? start - cells[0].r.left : 0;
            if (centered) offset += (edge - offset - cells.at(-1).r.right) / 2;
            fill(cells, continuing && !centered ? edge : 0, offset);
        }
    }
}

function firstFit(lo, hi, fits) {
    while (lo < hi) {
        const mid = Math.floor((lo + hi) / 2);
        if (fits(mid)) hi = mid;
        else lo = mid + 1;
    }
    fits(lo);
    return lo;
}

// Mixed start/end anchors share one wrap contour. Only the rows where
// a frame starts or ends can change the available column width.
function layoutPlates(plates, total, width, gap, lineHeight) {
    const placed = [];
    for (const plate of plates) {
        const {marker, x, w, lines} = plate;
        const after = marker.dataset.fromEnd;
        let row = after === undefined ? parseFloat(marker.style.getPropertyValue('--offset')) || 0 :
            Math.max(0, total - lines - Number(after));
        for (const other of placed) {
            if (row < other.end && row + lines > other.start &&
                x < other.x + other.w + gap && other.x < x + w + gap) row = other.end;
        }
        marker.style.setProperty('--plate-top', row * lineHeight + 'px');
        placed.push({...plate, start: row, end: row + lines});
        placed.sort((a,b) => a.start-b.start);
    }
    const cuts = [...new Set(placed.flatMap(p => [p.start,p.end]))].sort((a,b) => a-b);
    const steps = [];
    for (let i=1; i<cuts.length; i++) {
        const active = placed.filter(p => p.start < cuts[i] && p.end > cuts[i-1]);
        if (!active.length) continue;
        const available = active.reduce((n,p) => p.side === 'center' ? 0 : n - p.w - gap, width);
        const top = cuts[i-1]*lineHeight + 2, bottom = cuts[i]*lineHeight - 2;
        const x = Math.max(0, available);
        steps.push('100% '+top+'px', x+'px '+top+'px', x+'px '+bottom+'px', '100% '+bottom+'px');
    }
    return {shape:'polygon(' + steps.join(',') + ')', end:cuts.at(-1)*lineHeight};
}
