"""Measure the content column, image edges and individual XSF lines in Chrome."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread

from PIL import Image
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from check_images import FILES, Handler, PASSAGE, ROOT, SAMPLE

OFFSET_TEXT = PASSAGE.split('pas4')[0] + 'pas 4\u00e8s m\u00e9s.'
MINIMES = '\\ {8\u00f2lxbit1u4arupx4kxkijan\u00f3tib\u00f2lxn'


def check_minimes(browser):
    # Compare every caret against the original per-letter justification.
    # Both layouts can hit the margins even if syllables bunch together.
    assert browser.execute_script('''
        const source = arguments[0];
        loadIntoEditor(source);
        const block = editor.firstElementChild, content = block.querySelector('.md-track-content');
        const positions = () => {
            const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT);
            const result = [], range = new Range();
            while (walker.nextNode()) {
                const node = walker.currentNode;
                for (let i=0; i<node.length; i++) {
                    range.setStart(node,i);
                    range.collapse(true);
                    result.push(range.getBoundingClientRect().left);
                }
            }
            return result;
        };
        for (const width of [760,480,620,740,760]) {
            block.style.width = width+'px';
            layoutBlock(block);
            const actual = positions();
            clearGaps(content);
            content.style.width = width+'px';
            content.style.textJustify = 'inter-character';
            content.classList.add('is-justified');
            if (positions().some((x,i) => Math.abs(x-actual[i])>.1)) return false;
        }
        return getMarkdown() === source;
    ''', MINIMES), 'Forced minimes must be tracked by letter, not by syllable'


def check_word_breaks(browser):
    results = browser.execute_script(r'''
        const errors = [];
        for (const word of ['ka+'.repeat(7), 'ka+ka+-ka+ka+ka+', 'ka+**ka+ka+**ka+ka+',
                '[ka+ka+ka+  ka+ka+ka+', ']ka+ka+ka+ka+ka+', 'ka+ka+<ka+ka+ka+>',
                '{8\u00f2lxbit1u4arupx4', '}1234qwerty', 'ka+ka+\u00a0ka+ka+ka+']) {
            const source = 'ka+ka+ '+word;
            loadIntoEditor(source);
            const block = editor.firstElementChild;
            const words = block.querySelectorAll('.xsf-word');
            if (words.length !== 2) { errors.push([word, 'word count', words.length]); continue; }
            const cells = [...words[1].querySelectorAll('.xsf-syllable')];
            const width = words[1].getBoundingClientRect().width;
            const line = e => Math.round((e.getBoundingClientRect().top-block.getBoundingClientRect().top)/72);
            for (const delta of [8,0,-1,-25,0,8]) {
                block.style.width = (width+delta)+'px';
                layoutBlock(block);
                const rows = new Set(cells.map(line));
                if (delta < 0 ? rows.size < 2 : rows.size !== 1 || !rows.has(1))
                    errors.push([word, delta, [...rows]]);
                for (const cell of cells) {
                    if (cell.getBoundingClientRect().height > 72) errors.push([word, 'split syllable']);
                }
                for (const reset of block.querySelectorAll('.xsf-reset')) {
                    if (reset.getBoundingClientRect().width || line(reset.previousSibling)!==line(reset.nextSibling))
                        errors.push([word, 'broken reset']);
                }
                if (getMarkdown() !== source) errors.push([word, 'source changed']);
            }
        }
        // The entire image reference, including its @, moves together.
        const source = 'ka+'.repeat(7)+' @xkr\u00f3m.2.4.-1';
        loadIntoEditor(source);
        const line = editor.firstElementChild;
        editor.focus();
        restoreCaretPos(line,source.length);
        updateSyntaxVisibility();
        for (const width of [225,280,320,380]) {
            line.style.width = width+'px';
            layoutBlock(line);
            const ref = line.querySelector('.md-image-source');
            if (ref.getClientRects().length !== 1 || getMarkdown() !== source ||
                saveCaretPos(line) !== source.length) errors.push(['reference', width]);
        }
        editor.blur();
        // This word fits the full column but not the space beside a plate.
        for (const side of [0,1,2]) {
            const text = 'ka+'.repeat(25);
            loadIntoEditor(text+' @lluna.'+side+'.3');
            const frame = editor.querySelector('.md-image').getBoundingClientRect();
            const cells = [...editor.querySelectorAll('.xsf-syllable')];
            const rows = new Set(cells.map(e=>e.getBoundingClientRect().top));
            if (rows.size !== 1 || Math.min(...rows) < frame.bottom)
                errors.push(['split beside image', side, [...rows], frame.bottom]);
        }
        return errors;
    ''')
    assert not results, results
    print('Whole words, one-pixel threshold, resets, inline styles and frame clearance OK', flush=True)


def check_first_line(browser):
    results = browser.execute_script('''
        const [text, name] = arguments, errors=[];
        function measure(ref, pos, size, ratio) {
            loadIntoEditor('ka\\n\\n'.repeat(pos) + text + ref);
            const block=editor.lastElementChild;
            const image=block.querySelector('.md-image');
            block.style.fontSize=size+'px';
            if(image) image.style.setProperty('--ratio',ratio);
            layoutBlock(block);
            const top=block.getBoundingClientRect().top;
            const lh=parseFloat(getComputedStyle(block).lineHeight);
            const first=[...block.querySelectorAll('.xsf-syllable')].filter(s=>{
                const r=s.getBoundingClientRect();
                return (r.top+r.bottom)/2-top<lh;
            });
            return [first.length, Math.round((first.at(-1)?.getBoundingClientRect().right || 0) -
                block.getBoundingClientRect().left)];
        }
        for(const pos of [0,1,3]) for(const size of [48,43.2,52.8,60,37.5]){
            const plain=measure('',pos,size);
            for(const ratio of [.56,1,1.5,2.4,3]){
                const withImage=measure(' @'+name+'.2.4.1',pos,size,ratio);
                if (String(plain)!==String(withImage)) errors.push({pos,size,ratio,plain,withImage});
            }
        }
        return errors;
    ''', OFFSET_TEXT, 'xkr\u00f3m')
    print('First line: 75 comparisons,',len(results),'mismatches', results[:3], flush=True)
    return results


MEASURE = '''
const source = arguments[0];
loadIntoEditor(source);
const block = editor.firstElementChild, bounds = block.getBoundingClientRect();
const css = getComputedStyle(block);
const left = bounds.left + parseFloat(css.borderLeftWidth) + parseFloat(css.paddingLeft);
const right = bounds.right - parseFloat(css.paddingRight);
const frames = [...block.querySelectorAll('.md-image.is-ready')].map(marker=>{
    const {left,right,top,bottom}=marker.getBoundingClientRect();
    return {left,right,top,bottom,side:marker.dataset.side};
});
const rows = new Map(), lh = parseFloat(css.lineHeight);
const gap = Math.min(20, .04*(right-left));
for (const unit of block.querySelectorAll('.xsf-word:not(.is-long), .is-long .xsf-angle, ' +
      '.is-long .xsf-syllable:not(.xsf-angle *), .line-justify .xsf-syllable, .md-fit-content')) {
    const r = unit.getBoundingClientRect();
    const y = r.top + r.height/2;
    const n = Math.floor((y-bounds.top)/lh);
    let start=left, end=right;
    for (const frame of frames) {
        if (y < frame.top || y >= frame.bottom) continue;
        if (r.left < frame.left) end=Math.min(end,frame.left-gap);
        else start=Math.max(start,frame.right+gap);
    }
    const id = n+':'+start;
    if (!rows.has(id)) rows.set(id, {n, count:0, start, end, x:r.left, top:bounds.top+n*lh});
    const row=rows.get(id);
    row.count++;
    row.last = r.right;
}
return {width:right-left,left,right,gap,lh,source:getMarkdown()===source,align:css.textAlign,frames,
        rows:[...rows.values()], reset:[...block.querySelectorAll('.xsf-reset')].map(e=>e.getBoundingClientRect().width)};
'''


def audit(browser, out):
    passage = PASSAGE.split(' @')[0]
    errors = []
    ink, deviations, anchors = [], [], []
    check_word_breaks(browser)
    first_errors = check_first_line(browser)
    check_minimes(browser)
    assert browser.execute_script(r'''
        for(const prefix of ['', '\\ ']) for(const mode of ['','[',']','{','}']) {
            loadIntoEditor(prefix+mode+(mode==='}'?'2':'ka+').repeat(prefix?4:60));
            const block=editor.firstElementChild, units=[...block.querySelectorAll('.xsf-syllable')];
            const widths=()=>units.map(s=>s.getBoundingClientRect().width);
            const initial=widths();
            if (!block.querySelector('[data-wrap-gap], .md-track-content.is-justified')) return false;
            // Force a new shaping run, bypassing Chrome's inline layout cache.
            block.hidden = true;
            void block.offsetWidth;
            block.hidden = false;
            if(widths().some((w,i)=>Math.abs(w-initial[i])>.05)) return false;
        }
        return true;
    '''), 'A layout rebuild changed the XSF mode or kerning'
    for width in (1280, 768, 617, 420, 390, 375, 320):
        browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride',
            dict(width=width, height=1200, deviceScaleFactor=1, mobile=width < 700))
        for label, source in [
                ('plain', passage), ('continuous', SAMPLE*4), ('center', PASSAGE),
                ('short', 'ka na '*35 + '@lluna.0.2'),
                ('portrait', passage+' @lluna.0.3'), ('left', passage+' @lluna.1.3'),
                ('right', passage+' @lluna.2.3'), ('offset', passage+' @mar.0.2.1'),
                ('double', '@lluna.1.2 @lluna.2.2 '+passage),
                ('middle', SAMPLE + ' @lluna.0.2 ' + passage),
                ('full', passage+' @mar.0.0.1'), ('before', '@lluna.1.3.2 '+passage),
                ('wide-left', passage+' @mar.1.2'), ('wide-right', passage+' @mar.2.2'),
                ('xkrom', OFFSET_TEXT+' @xkr\u00f3m.2.4.1'),
                ('end', OFFSET_TEXT+' @xkr\u00f3m.2.4.-0'),
                ('end1', OFFSET_TEXT+' @xkr\u00f3m.2.4.-1'),
                ('end-left', '@lluna.1.2.-2 '+passage*2),
                ('end-middle', passage*2+' @lluna.0.2.-1'),
                ('end-full', passage*2+' @mar.2.0.-1'),
                ('end-double', '@lluna.1.1 '+passage+' @lluna.2.2.-1'),
                ('heading-picture', '## '+passage+' @lluna.0.1.1'),
                ('quote', '> '+passage+' @lluna.2.2'), ('list', '- '+passage+' @lluna.1.2'),
                ('title', '# '+passage), ('bold', '**'+passage+'**'),
                ('reset', '[ka+ka+  ka+ka+'*10), ('mode','{'+SAMPLE*3),
                ('force', '\\ ka+ka+ka+ka+'), ('force-mixed', '\\ {2\u00e9skxbust\u00e8n\u00f3stadxk\u00f24txmmi'),
                ('force-minimes', MINIMES),
                ('force-reset', '\\ [ka+ka+  ka+ka+'), ('force-words', '\\ ka+ka+ ka+ka+'),
                ('fit', '\u00ac ka+ka+ka+ka+'), ('centered','| ka+ka+ka+ka+')]:
            metrics = browser.execute_script(MEASURE, source)
            rows = metrics['rows']
            assert metrics['source'] and not any(metrics['reset']), (width, label, metrics['reset'])
            assert len(metrics['frames']) == source.count('@') and rows, (width, label)
            if label.startswith('end'):
                frame = metrics['frames'][-1]
                below = {row['n'] for row in rows if row['top']+metrics['lh']/2 >= frame['bottom']}
                expected = int(source.split('.-')[1].split()[0])
                if len(below) != expected:
                    anchors.append((width, label, expected, len(below)))
                if not expected and frame['left'] - metrics['left'] > 120:
                    if abs(rows[-1]['top'] + metrics['lh'] - frame['bottom']) >= .1:
                        anchors.append((width, label, rows[-1]['top']+metrics['lh'],frame['bottom']))
            shot = None
            for i, row in enumerate(rows):
                l = row['x'] - row['start']
                r = row['end'] - row['last']
                if label == 'centered':
                    assert abs(l-r) < .1, (width, label, l, r)
                    continue
                lone = (i+1 < len(rows) and row['count'] == 1 and
                        row['end'] < metrics['right'] and row['start'] == metrics['left'])
                justify = lone or (i+1 < len(rows) and row['count'] > 1) or label.startswith(('force','fit'))
                error = max(-l if lone else abs(l), abs(r) if justify else -r)
                deviations.append(error)
                if error > .15:
                    errors.append((width,label,row['n'],round(l,2),round(r,2),row['count']))
                if row['start'] == metrics['left'] and row['end'] == metrics['right']:
                    continue
                if row['top'] + metrics['lh'] > 1200:
                    continue
                if shot is None:
                    shot = Image.open(BytesIO(browser.get_screenshot_as_png())).convert('L').point(
                        lambda v: 255 if v > 128 else 0)
                x = round(row['start'] - metrics['gap'])
                y = round(row['top'] + 4)
                end = round(row['end'] + metrics['gap'])
                box = shot.crop((x,y,end,round(row['top']+metrics['lh']-4))).getbbox()
                assert box, (width,label,row)
                if row['start'] != metrics['left']:
                    ink.append((box[0],width,label,row['n'],'start'))
                if row['end'] != metrics['right'] and justify:
                    ink.append((end-x-box[2],width,label,row['n'],'end'))
            if out and label in ('center', 'right', 'offset','xkrom','end','end1'):
                browser.save_screenshot(str(out / f'margin-{width}-{label}.png'))
            if label == 'short' and width >= 390:
                assert browser.execute_script('''
                    const frame=editor.querySelector('.md-image').getBoundingClientRect();
                    const right=[...editor.querySelectorAll('.xsf-syllable')].filter(s=>{
                        const r=s.getBoundingClientRect();
                        return r.left>=frame.right && r.top<frame.bottom;
                    });
                    return right.length>0 && right.every(s=>{
                        const r=s.getBoundingClientRect(), x=r.left+r.width*.35, y=r.top+r.height/2;
                        const range=document.caretRangeFromPoint(x,y);
                        return range && s.contains(range.startContainer);
                    });
                '''), ('Caret to the right of a center image',width)
    print(f'{len(deviations)} segments, max error {max(deviations):.3f}px; '
          f'{len(ink)} ink margins, min {min(ink)}, max {max(ink)}', flush=True)
    assert not errors, (len(errors), errors[:25])
    assert not first_errors, first_errors[:3]
    assert not anchors, anchors
    assert min(ink)[0] > 0, min(ink)


def check(url, out):
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--window-size=1280,1250')
    with webdriver.Chrome(options=options) as browser:
        browser.get(url)
        wait = WebDriverWait(browser, 10)
        run = browser.execute_script
        wait.until(lambda _: run('return getComputedStyle(editor).opacity') == '1')
        source = '@mar @lluna'
        assert browser.execute_async_script(FILES, source) is False
        browser.execute_async_script('window.addJpeg(arguments[0]).then(arguments[1])', 'xkr\u00f3m.jpg')
        browser.find_element(By.CSS_SELECTOR, '.md-image-source').click()
        run('editor.blur()')
        wait.until(lambda _: run('return editor.querySelectorAll(".is-ready").length') == 2)
        run('loadIntoEditor(arguments[0])', PASSAGE)
        wait.until(lambda _: run('return !!editor.querySelector(".md-image.is-ready")'))
        if out:
            out.mkdir(parents=True, exist_ok=True)
        audit(browser, out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.published:
        check('https://thntx.github.io/Septryon/', args.out)
    else:
        handler = partial(Handler, directory=str(ROOT))
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                check(f'http://127.0.0.1:{server.server_port}/', args.out)
            finally:
                server.shutdown()
                worker.join()
