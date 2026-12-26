(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.XSFSyllables = api;
})(typeof globalThis === 'object' ? globalThis : this, function () {
    'use strict';

    const ALPHABET = new Set("xaieuoy6w2\u00e7hsz1jk5gq\u00bat3dc\u00a1p8bfvlr74n09m\u00f1'");
    const SHIFT = Object.fromEntries(Object.entries({
        '\u00ba': '\u00aa', '1': '!', '2': '"', '3': '\u00b7', '4': '$',
        '5': '%', '6': '&', '7': '/', '8': '(', '9': ')', '0': '=',
        "'": '?', '\u00a1': '\u00bf'
    }).map(([a, b]) => [b, a]));
    const MODES = { '[': 'bkk', ']': 'ktb', '{': 'minima', '}': 'number' };
    const DIGITS = new Set('\u00ba1234567890qwertyuiopasdfghjkl\u00f1z');
    const GLIDES = new Set(['y', 'w', '6', '2']);
    const AFFRICATES = new Set(['t1', '3j', 'ts', '3z']);
    const MARK = /\p{M}/u;
    const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' });

    function letter(ch) {
        const base = SHIFT[ch] || ch.toLowerCase();
        const vowel = /^[aeioux][\u0300\u0301]*$/.test(base.normalize('NFD'));
        if (!vowel && !ALPHABET.has(base) && base !== ':' && base !== ';') return null;
        return { base: vowel ? base.normalize('NFD')[0] : base, vowel,
            lower: !SHIFT[ch] && ch === ch.toLowerCase() };
    }

    function onset(chars) {
        if (!chars.length) return true;
        if (chars.some(c => c === ':' || c === ';')) return false;
        if (chars.length === 1) return true;
        if (GLIDES.has(chars[chars.length - 1])) return onset(chars.slice(0, -1));
        if (chars.length !== 2) return false;
        const pair = chars.join('');
        if (AFFRICATES.has(pair)) return true;
        return 'p8bfvk5g'.includes(chars[0]) && 'lr'.includes(chars[1]) ||
            't3d'.includes(chars[0]) && chars[1] === 'r';
    }

    function runBreaks(tokens, mode) {
        if (tokens.length < 2) return [];
        if (mode === 'number') {
            const result = [];
            for (let i = 0; i < tokens.length; i++) {
                if (tokens[i].lower && DIGITS.has(tokens[i].base) &&
                    i + 1 < tokens.length && tokens[i + 1].lower &&
                    'xcv'.includes(tokens[i + 1].base) && !tokens[i].postfix) i++;
                if (i + 1 < tokens.length) result.push(tokens[i + 1].start);
            }
            return result;
        }

        // All three composition modes match CV before matching leftover VC.
        const group = tokens.map((_, i) => i);
        const paired = tokens.map(() => false);
        const pair = (i, inverse) => {
            const a = tokens[i], b = tokens[i + 1];
            if (!a.lower || !b.lower || a.postfix || paired[i] || paired[i + 1]) return;
            if (a.vowel === inverse && b.vowel !== inverse &&
                a.base !== ':' && a.base !== ';' && b.base !== ':' && b.base !== ';') {
                group[i + 1] = i;
                paired[i] = paired[i + 1] = true;
            }
        };
        if (mode === 'kib' || mode === 'bkk' || mode === 'ktb') {
            for (let i = 0; i + 1 < tokens.length; i++) pair(i, false);
            for (let i = 0; i + 1 < tokens.length; i++) pair(i, true);
        }

        const nuclei = tokens.flatMap((t, i) => t.vowel ? [i] : []);
        const result = [];
        for (let v = 1; v < nuclei.length; v++) {
            const left = nuclei[v - 1], right = nuclei[v];
            let start = right;
            for (let i = right - 1; i >= Math.max(left + 1, right - 3); i--) {
                if (onset(tokens.slice(i, right).map(t => t.base))) start = i;
            }
            // Keep both syllables together if a ligature straddles the boundary.
            if (start > 0 && group[start] !== group[start - 1] &&
                tokens[start].base !== ':' && tokens[start].base !== ';') result.push(tokens[start].start);
        }
        return result;
    }

    function segment(text, initialMode = 'kib') {
        const parts = [];
        let mode = initialMode, runMode = mode, start = 0, i = 0, tokens = [];
        const push = (value, space = false) => { if (value) parts.push({ text: value, space }); };
        const flush = end => {
            const breaks = runBreaks(tokens, runMode);
            let from = start;
            for (const at of breaks) { push(text.slice(from, at)); from = at; }
            push(text.slice(from, end));
            tokens = []; start = end;
        };
        while (i < text.length) {
            let ch = String.fromCodePoint(text.codePointAt(i));
            if (ch in MODES) {
                if (tokens.length) flush(i);
                mode = MODES[ch]; runMode = mode;
                i += ch.length;
                continue;
            }
            let from = i;
            if ((ch === '`' || ch === '\u00b4') && i + 1 < text.length && letter(text[i + 1])?.vowel) {
                i++; ch = text[i];
            }
            const info = letter(ch);
            if (info) {
                i += ch.length;
                while (i < text.length && MARK.test(String.fromCodePoint(text.codePointAt(i))))
                    i += String.fromCodePoint(text.codePointAt(i)).length;
                const raw = text.slice(from, i);
                if (mode === 'number' && !(info.lower && raw === info.base &&
                    (DIGITS.has(info.base) || 'xcv:;'.includes(info.base)))) {
                    flush(from); mode = runMode = 'kib';
                }
                tokens.push({ ...info, start: from, end: i, postfix: false });
                continue;
            }
            if ((ch === '+' || ch === '*') && tokens.length) {
                i += ch.length;
                while (i < text.length && MARK.test(String.fromCodePoint(text.codePointAt(i))))
                    i += String.fromCodePoint(text.codePointAt(i)).length;
                tokens[tokens.length - 1].end = i;
                tokens[tokens.length - 1].postfix = true;
                continue;
            }
            flush(from);
            if (/\s/u.test(ch)) {
                const match = text.slice(i).match(/^\s+/u)[0];
                push(match, true); i += match.length;
                if (match.includes('  ') || /[\r\n\t]/.test(match)) mode = 'kib';
            } else {
                i += ch.length;
                while (i < text.length && MARK.test(String.fromCodePoint(text.codePointAt(i))))
                    i += String.fromCodePoint(text.codePointAt(i)).length;
                // Keep sentence punctuation with the preceding syllable.
                if (/[.,\u2026]/u.test(ch) && parts.length && !parts[parts.length - 1].space)
                    parts[parts.length - 1].text += ch;
                else push(text.slice(from, i));
                if (!'.,-_<>+*'.includes(ch)) mode = 'kib';
            }
            start = i; runMode = mode;
        }
        flush(text.length);
        return { parts, mode };
    }

    function angleGroups(parts) {
        const cuts = parts.map(() => false);
        const separator = part => part === ' ' || /[\r\n]/.test(part);
        const bridge = part => /^(?: {2}|[^\S \r\n])+$/u.test(part);
        for (let i = 0; i < parts.length; i++) {
            if (/<\p{M}*$/u.test(parts[i])) {
                for (let j = i + 1; j < parts.length && !separator(parts[j]); j++) {
                    cuts[j] = true;
                    if (!bridge(parts[j])) break;
                }
            }
            if (parts[i].startsWith('>')) {
                for (let j = i - 1; j >= 0 && !separator(parts[j]); j--) {
                    cuts[j + 1] = true;
                    if (!bridge(parts[j])) break;
                }
            }
        }
        const groups = [];
        for (let i = 1; i < cuts.length; i++) {
            if (!cuts[i]) continue;
            const start = i - 1;
            while (cuts[i + 1]) i++;
            groups.push([start, i]);
        }
        return groups;
    }

    function decorate(block) {
        const document = block.ownerDocument;
        const walker = document.createTreeWalker(block, 4);
        const nodes = [];
        while (walker.nextNode()) nodes.push(walker.currentNode);
        const justified = block.classList.contains('line-justify');
        const angles = !justified && /[<>]/.test(block.textContent);
        const units = [];
        let leading = justified, afterOpener = false;
        let mode = 'kib';
        for (const node of nodes) {
            // Monospace Markdown syntax starts a separate font-shaping run.
            if (node.parentElement.closest('.md-syntax')) { mode = 'kib'; continue; }
            const result = segment(node.data, mode);
            mode = result.mode;
            if (!angles && !result.parts.some(p => !p.space || p.text.includes('  '))) continue;
            const run = document.createElement('span');
            run.className = 'xsf-run';
            for (const part of result.parts) {
                if (part.space) {
                    leading = false;
                    const chunks = angles ? part.text.match(/ {2}| |\r\n|[\s]/gu) : part.text.split(/( {2})/);
                    for (const chunk of chunks) {
                        if (chunk === '  ') {
                            const reset = document.createElement('span');
                            reset.className = 'xsf-reset';
                            reset.textContent = chunk;
                            run.append(reset);
                            if (angles) units.push(reset);
                        } else if (chunk) {
                            // A space beside a displaced syllable must carry
                            // its caret with it, even on the far side of a frame.
                            const whitespace = document.createElement('span');
                            whitespace.className = 'xsf-space';
                            whitespace.textContent = chunk;
                            run.append(whitespace);
                            if (angles) units.push(whitespace);
                        }
                    }
                } else {
                    const syllable = document.createElement('span');
                    syllable.className = 'xsf-syllable';
                    if (justified && (leading || /[\[\]{}]/u.test(part.text))) {
                        // Keep shaping across the opener but exclude it from inter-character expansion.
                        for (const [index, chunk] of part.text.split(/([\[\]{}]+)/u).entries()) {
                            if (!chunk) continue;
                            if (index % 2) {
                                if (leading) afterOpener = true;
                                const opener = document.createElement('span');
                                opener.className = 'xsf-mode';
                                opener.textContent = chunk;
                                syllable.append(opener);
                            } else {
                                if (leading && afterOpener) {
                                    // Blink otherwise moves the opener's expansion before the first ink.
                                    const first = graphemes.segment(chunk).containing(0).segment;
                                    const start = document.createElement('span');
                                    start.className = 'xsf-mode-start';
                                    start.textContent = first;
                                    syllable.append(start, chunk.slice(first.length));
                                } else syllable.append(chunk);
                                leading = false;
                            }
                        }
                    } else syllable.textContent = part.text;
                    run.append(syllable);
                    if (angles) units.push(syllable);
                }
            }
            node.replaceWith(run);
        }
        if (!angles) return;
        const groups = angleGroups(units.map(node => node.textContent));
        if (!groups.length) return;
        // A protected pair can straddle Markdown; keep cloned inline fragments linked.
        block.querySelectorAll('.md-inline').forEach((inline, index) => {
            inline.dataset.angleInline = index;
        });
        for (const [first, last] of groups.reverse()) {
            const range = document.createRange();
            range.setStartBefore(units[first]);
            range.setEndAfter(units[last]);
            const group = document.createElement('span');
            group.className = 'xsf-angle';
            group.append(range.extractContents());
            range.insertNode(group);
        }
    }

    return { segment, decorate, angleGroups };
});
