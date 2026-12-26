// Re-decoration replaces native undo targets. Store the source and selection,
// never generated spans, image URLs or file handles.
function createEditHistory(editor, renderLines, restorePoint, onChange) {
    const undo = [], redo = [];
    let pending, group;

    function point(node, offset) {
        if (!node || !editor.contains(node)) return [0, 0];
        if (node === editor) {
            if (offset < editor.children.length) return [offset, 0];
            return [editor.children.length - 1, editor.lastElementChild?.textContent.length || 0];
        }
        let block = node;
        while (block.parentNode !== editor) block = block.parentNode;
        const range = document.createRange();
        range.selectNodeContents(block);
        range.setEnd(node, offset);
        return [Array.prototype.indexOf.call(editor.children, block), range.toString().length];
    }

    function capture() {
        const sel = getSelection();
        const focus = point(sel.focusNode, sel.focusOffset);
        return {
            lines: Array.from(editor.children, block => ({
                text: block.textContent, soft: block.hasAttribute('data-soft-line')
            })),
            anchor: sel.isCollapsed ? focus : point(sel.anchorNode, sel.anchorOffset),
            focus, scroll: window.scrollY
        };
    }

    function begin(type, data) {
        const before = capture();
        const kind = type === 'insertText' && data && !/\s/u.test(data) ? 'typing' :
            ['deleteContentForward', 'deleteContentBackward'].includes(type) ? type : null;
        pending = { before, kind };
        const ends = [before.anchor, before.focus];
        const last = before.lines.length - 1;
        return before.anchor !== before.focus && last >= 0 &&
            ends.some(([i, pos]) => i === 0 && pos === 0) &&
            ends.some(([i, pos]) => i === last && pos === before.lines[last].text.length);
    }

    function finish() {
        if (!pending) return;
        const { before, kind } = pending;
        pending = null;
        const after = capture();
        const sameCount = before.lines.length === after.lines.length;
        if (sameCount && before.lines.every((line, i) =>
            line.text === after.lines[i].text && line.soft === after.lines[i].soft)) return;
        const now = performance.now();
        const continuous = sameCount && before.focus === before.anchor && kind && group?.kind === kind &&
            now - group.time < 900 && group.focus.every((v, i) => v === before.focus[i]);
        if (!continuous) {
            undo.push(before);
            if (undo.length > 150) undo.shift();
        }
        redo.length = 0;
        group = kind && (sameCount || kind === 'typing') ? {kind, time: now, focus: after.focus} : null;
    }

    function step(forward) {
        const state = (forward ? redo : undo).pop();
        if (!state) return;
        pending = group = null;
        (forward ? undo : redo).push(capture());
        getSelection().removeAllRanges();
        renderLines(state.lines);
        editor.focus({preventScroll: true});
        const position = ([line, offset]) => restorePoint(editor.children[line] || editor.firstElementChild, offset);
        getSelection().setBaseAndExtent(...position(state.anchor), ...position(state.focus));
        window.scrollTo({top: state.scroll, behavior: 'instant'});
        onChange();
    }

    function reset() {
        undo.length = redo.length = 0;
        pending = group = null;
    }

    editor.addEventListener('keydown', event => {
        if (event.isComposing || event.altKey || !(event.ctrlKey || event.metaKey)) return;
        const key = event.key.toLowerCase();
        if (key !== 'z' && key !== 'y') return;
        event.preventDefault();
        step(key === 'y' || event.shiftKey);
    });

    return { begin, finish, step, reset };
}
