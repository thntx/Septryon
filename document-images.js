(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.DocumentImages = api;
})(globalThis, function () {
    'use strict';

    const formats = ['png', 'webp', 'jpg', 'jpeg', 'jfif', 'jpe', 'avif', 'gif', 'svg', 'bmp'];
    const positions = ['center', 'left', 'right'];
    const key = name => name.normalize('NFC').toLowerCase();

    // Reserve dots for options. Quotes allow spaces and dots in the basename.
    function* references(text, includeDrafts = false) {
        // Keep the entire token in Latin while a quote or option is incomplete.
        const token = /(?<![\p{L}\p{M}\p{N}_@\\])@(?:"[^"\r\n]*"?|[\p{L}\p{M}\p{N}_-]*)(?:\.[\p{L}\p{M}\p{N}_-]+)*(?![\p{L}\p{M}\p{N}_\/\\@-]|\.[\p{L}\p{M}\p{N}_-])/gu;
        const complete = /^@(?:"([^"\/\\:\r\n]+)"|([\p{L}\p{M}\p{N}_-]+))(?:\.([012])(?:\.(0|[1-9]\d*)(?:\.(\d+))?)?)?$/u;
        // A trailing Markdown break is not a path component.
        const line = text.replace(/\\(?=[ \t]*$)/u, '');
        for (const match of line.matchAll(token)) {
            const source = match[0];
            const [, quoted, plain, position = '0', count = '3', skip = '0'] = source.match(complete) || [];
            const name = quoted ?? plain;
            const lines = Number(count);
            const offset = Number(skip);
            if (!Number.isSafeInteger(lines) || !Number.isSafeInteger(offset) || !name?.trim() || /^\.+$/.test(name)) {
                if (includeDrafts) yield { source, index: match.index };
                continue;
            }
            yield { source, index: match.index, name, side: positions[position], lines, offset };
        }
    }

    async function imageIndex(entries) {
        const index = new Map();
        for await (const entry of entries) {
            if (entry.kind === 'directory') continue;
            const dot = entry.name.lastIndexOf('.');
            const priority = formats.indexOf(entry.name.slice(dot + 1).toLowerCase());
            if (dot <= 0 || priority < 0) continue;
            const name = key(entry.name.slice(0, dot));
            const previous = index.get(name);
            if (!previous || priority < previous.priority ||
                (priority === previous.priority && entry.name < previous.entry.name)) {
                index.set(name, { entry, priority });
            }
        }
        return index;
    }

    async function containsDocument(directory, handle) {
        if (!handle) return true;
        try {
            const sibling = await directory.getFileHandle(handle.name);
            return await sibling.isSameEntry(handle);
        } catch { return false; }
    }

    function create(editor, chooseFolder) {
        let index = new Map();
        let linkedFolder = null;
        let retryTimer;
        const cache = new Map();
        const selector = '.md-image';

        // A directory listing is a snapshot. Recheck unresolved references
        // after typing or returning from the file manager, without polling.
        function retryMissing() {
            if (!linkedFolder) return;
            clearTimeout(retryTimer);
            retryTimer = setTimeout(refreshMissing, 350);
        }

        async function refreshMissing() {
            const source = linkedFolder;
            const pending = '.md-image:not(.is-ready)';
            if (!source || !editor.querySelector(pending)) return;
            let fresh;
            try {
                if (!await containsDocument(source.directory, source.handle)) return;
                fresh = await imageIndex(source.directory.values());
            } catch { return; } // A click can re-authorize folder access.
            if (source !== linkedFolder) return;
            for (const marker of editor.querySelectorAll(pending)) {
                const id = key(marker.dataset.name);
                if (!fresh.has(id)) continue;
                index.set(id, fresh.get(id));
                if (cache.get(id)?.failed) cache.delete(id);
                bind(marker);
            }
        }

        window.addEventListener('focus', retryMissing);
        document.addEventListener('visibilitychange', () => {
            if (!document.hidden) retryMissing();
        });

        async function read(record) {
            const { entry } = record;
            const file = entry.getFile ? await entry.getFile() : entry;
            if (cache.get(key(record.name)) !== record) return;
            const url = URL.createObjectURL(file);
            record.url = url;
            const image = new Image();
            image.src = url;
            await image.decode();
            const ratio = image.naturalWidth / image.naturalHeight;
            if (!Number.isFinite(ratio) || ratio <= 0) throw new Error('Invalid image dimensions');
            record.ratio = ratio;
        }

        function show(marker, record) {
            if (!marker.isConnected || cache.get(key(record.name)) !== record) return;
            if (!record.ratio) {
                marker.title = "No s'ha pogut llegir la imatge. Torna a triar la carpeta.";
                return;
            }
            marker.style.setProperty('--ratio', record.ratio);
            marker.style.setProperty('--photo', 'url("' + record.url + '")');
            marker.title = record.entry.name;
            marker.classList.add('is-ready');
        }

        function bind(marker) {
            const name = marker.dataset.name;
            const id = key(name);
            const match = index.get(id);
            if (!match) {
                marker.title = linkedFolder ?
                    'No trobo "' + name + '" a "' + linkedFolder.directory.name + '". Clica per tornar a vincular la carpeta.' :
                    "Vincula la carpeta del document";
                retryMissing();
                return;
            }
            let record = cache.get(id);
            if (!record) {
                record = { entry: match.entry, name };
                cache.set(id, record);
                record.ready = read(record).catch(() => {
                    record.failed = true;
                    if (record.url) URL.revokeObjectURL(record.url);
                });
            }
            if (record.ratio) show(marker, record);
            else record.ready.then(() => {
                show(marker, record);
                const block = marker.closest('.has-images');
                if (block?.isConnected) layout(block);
            });
        }

        function setIndex(next = new Map(), source = null) {
            clearTimeout(retryTimer);
            linkedFolder = source;
            for (const record of cache.values()) {
                if (record.url) URL.revokeObjectURL(record.url);
            }
            cache.clear();
            index = next;
            for (const marker of editor.querySelectorAll(selector)) {
                marker.classList.remove('is-ready');
                marker.style.removeProperty('--photo');
                bind(marker);
            }
            editor.querySelectorAll('.has-images').forEach(layout);
        }

        function decorate(block) {
            if (!block.textContent.includes('@')) return;
            const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
            const nodes = [];
            while (walker.nextNode()) {
                const node = walker.currentNode;
                if (node.data.includes('@') && !node.parentElement.closest('.md-code, .md-syntax')) nodes.push(node);
            }
            for (const node of nodes) {
                const text = node.data;
                const fragment = document.createDocumentFragment();
                let from = 0;
                for (const ref of references(text, true)) {
                    const start = ref.index, end = start + ref.source.length;
                    fragment.append(text.slice(from, start));
                    from = end;
                    const syntax = document.createElement('span');
                    syntax.textContent = ref.source;
                    if (!ref.name) {
                        syntax.className = 'md-syntax md-image-draft';
                        fragment.append(syntax);
                        continue;
                    }
                    const marker = document.createElement('span');
                    marker.className = 'md-image';
                    marker.dataset.name = ref.name;
                    marker.dataset.side = ref.side;
                    if (ref.lines === 0) marker.classList.add('is-full-width');
                    else marker.style.setProperty('--lines', ref.lines);
                    if (ref.offset) {
                        marker.classList.add('is-offset');
                        marker.style.setProperty('--offset', ref.offset + 'lh');
                    }
                    syntax.className = 'md-syntax md-image-source';
                    marker.append(syntax);
                    fragment.append(marker);
                    if (/^\\[ \t]*$/.test(text.slice(end))) {
                        syntax.textContent += '\\';
                        from++;
                    }
                    // A final period may be punctuation or the start of the next option.
                    if (text[end] === '.') {
                        const dot = document.createElement('span');
                        dot.className = 'md-syntax md-image-draft md-image-dot';
                        dot.textContent = '.';
                        fragment.append(dot);
                        from++;
                    }
                }
                if (from) {
                    fragment.append(text.slice(from));
                    node.replaceWith(fragment);
                }
            }
            const markers = block.querySelectorAll(selector);
            if (!markers.length) return;
            block.classList.add('has-images');
            for (const marker of markers) {
                // Keep separator spaces in the file, but not against a margin or a centered plate.
                const prev = marker.previousSibling, next = marker.nextSibling;
                const before = prev?.nodeType === Node.TEXT_NODE ? prev.data : '';
                const after = next?.nodeType === Node.TEXT_NODE ? next.data : '';
                const centered = markers.length > 1 && marker.dataset.side === 'center';
                const alone = markers.length === 1 && !before.trim() && !after.trim();
                if (after && (alone || (/^ (?! )/.test(after) &&
                    (centered || !before.trim() || /(?<! ) $/.test(before))))) {
                    const count = alone ? after.length : 1;
                    marker.append(separator(after.slice(0, count)));
                    next.deleteData(0, count);
                }
                if (before && (alone || (/(?<! ) $/.test(before) && (centered || !after.trim())))) {
                    const count = alone ? before.length : 1;
                    marker.prepend(separator(before.slice(-count)));
                    prev.deleteData(prev.length - count, count);
                }
                bind(marker);
            }
        }

        function separator(text) {
            const space = document.createElement('span');
            space.className = 'md-syntax md-image-space';
            space.textContent = text;
            return space;
        }

        function clearGaps(block) {
            for (const unit of block.querySelectorAll('[data-wrap-gap]')) {
                unit.style.removeProperty('margin-inline-start');
                delete unit.dataset.wrapGap;
            }
        }

        // CSS has no center float. Move the first whole syllable that would
        // cross the frame to its right, then let the browser wrap the rest.
        function wrapCenter(block, frame, gap, right) {
            const units = block.querySelectorAll('.xsf-angle, .xsf-syllable:not(.xsf-angle *)');
            const leftEdge = frame.left - gap, rightEdge = frame.right + gap;
            const beside = r => (r.top+r.bottom)/2 >= frame.top && (r.top+r.bottom)/2 < frame.bottom;
            const overlaps = r => r.right > leftEdge + 0.1 && r.left < rightEdge - 0.1;
            for (const unit of units) {
                let r = unit.getBoundingClientRect();
                if (r.top >= frame.bottom) break;
                if (!beside(r) || !overlaps(r)) continue;
                if (r.width > right - rightEdge) return false;
                unit.dataset.wrapGap = '';
                let space = 0;
                for (let pass = 0; pass < 3 && r.left < rightEdge - 0.1; pass++) {
                    space += rightEdge - r.left;
                    unit.style.marginInlineStart = space + 'px';
                    r = unit.getBoundingClientRect();
                }
            }
            // Justification can change earlier spaces on a line after a wrap.
            for (const unit of units) {
                const r = unit.getBoundingClientRect();
                if (r.top >= frame.bottom) break;
                if (beside(r) && (r.right > right + 0.1 ||
                    (r.right > frame.left - gap/2 && r.left < frame.right + gap/2))) return false;
            }
            return true;
        }

        function layout(block) {
            clearGaps(block);
            block.classList.remove('wrap-image', 'wrap-start');
            const markers = block.querySelectorAll(selector);
            if (markers.length !== 1 || !block.querySelector('.xsf-syllable')) return;
            const marker = markers[0];
            if (!marker.matches('.is-ready:not(:has(.is-editing))')) return;
            const bounds = block.getBoundingClientRect();
            const style = getComputedStyle(block);
            const padding = parseFloat(style.paddingLeft);
            const width = bounds.width - padding - parseFloat(style.paddingRight)
                - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth);
            const gap = Math.min(20, width * .04);
            const side = marker.dataset.side;
            const set = (key, n) => block.style.setProperty('--wrap-' + key, n + 'px');
            set('column', width);
            set('width', 0);
            block.classList.add('wrap-image');
            const rect = marker.getBoundingClientRect();
            const room = width - rect.width;
            const start = rect.top - bounds.top;
            set('left', padding + (side === 'center' ? room/2 : side === 'right' ? room : 0));
            set('start', start);
            set('end', start + rect.height);
            block.style.setProperty('--wrap-side', side === 'right' ? 'right' : 'left');
            if (side !== 'center') {
                set('width', Math.min(width, rect.width + gap));
                return;
            }
            const frame = marker.getBoundingClientRect();
            if (room/2 > gap) {
                if (wrapCenter(block, frame, gap, frame.right + room/2)) return;
                clearGaps(block);
                block.classList.add('wrap-start');
                if (wrapCenter(block, frame, gap, frame.right + room/2)) return;
                clearGaps(block);
                block.classList.remove('wrap-start');
            }
            set('width', width);
        }

        editor.addEventListener('click', event => {
            const marker = event.target.closest(selector);
            if (!marker || !window.getSelection().isCollapsed) return;
            const source = marker.querySelector('.md-image-source');
            if (!marker.classList.contains('is-ready')) {
                window.getSelection().collapse(marker, marker.childNodes.length);
                chooseFolder();
            } else if (!marker.querySelector('.is-editing')) {
                editor.focus();
                window.getSelection().collapse(source.firstChild, 1);
            }
        });

        return { decorate, setIndex, layout };
    }

    return { references, imageIndex, containsDocument, create };
});
