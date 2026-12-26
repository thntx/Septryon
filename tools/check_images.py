"""Check local plates in headless Chrome with real, isolated browser filesystem handles."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = 'ilx4\u00e9+stxdxmxt\u00e9\u00f34+skxkrxwa+bx93xta+nx9ta+nxlfi4mxm\u00e9+9.'
DOCUMENT = ('@lluna.left.3 ' + SAMPLE * 2 + '\n\n@mar.center.3\n\n' +
            SAMPLE[:8] + ' @lluna.right.2 ' + SAMPLE + '\n\n' +
            'ka @mar.center.2 na\n\n@mar.right.1\n\n@mar.left.1\n\n' +
            '@"cel blau".1\n\n' + chr(96) + '@mar' + chr(96) + ' a@mar \\@mar')

# The only stubbed APIs are the two OS dialogs. The handles, IndexedDB,
# autosave, object URLs, decoders, CSS and selection are the real ones.
FILES = '''
const [text, done] = arguments;
(async () => {
    const root = await navigator.storage.getDirectory();
    const folder = await root.getDirectoryHandle('book', {create: true});
    async function put(name, data, dir = folder) {
        const handle = await dir.getFileHandle(name, {create: true});
        const stream = await handle.createWritable();
        await stream.write(data);
        await stream.close();
        return handle;
    }
    const doc = await put('book.md', text);
    await put('book.md', 'other', root);
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    async function paint(name, w, h) {
        canvas.width = w;
        canvas.height = h;
        const sky = ctx.createLinearGradient(0,0,0,h);
        sky.addColorStop(0, '#162433'); sky.addColorStop(1, '#ebccad');
        ctx.fillStyle = sky; ctx.fillRect(0,0,w,h);
        ctx.fillStyle = '#fff8de'; ctx.beginPath();
        ctx.arc(w*0.56,h*0.4,Math.min(w,h)*0.12,0,2*Math.PI); ctx.fill();
        for (let i=0; i<4; i++) {
            ctx.fillStyle = ['#626572','#484c57','#333941','#171c22'][i];
            ctx.beginPath(); ctx.moveTo(0,h);
            for(let x=0;x<=w;x++) ctx.lineTo(x, h*(0.6+i*0.115+0.12*Math.sin(5*x/w+2*i)
                +0.025*Math.cos(23*x/w-2*i)+0.01*Math.sin(x*0.31)));
            ctx.lineTo(w,h); ctx.fill();
        }
        await put(name, await new Promise(resolve => canvas.toBlob(resolve)));
    }
    await paint('lluna.PNG', 400, 500);
    await paint('mar.png', 900, 450);
    await paint('cel blau.png', 600, 600);
    window.showOpenFilePicker = async () => [doc];
    window.showDirectoryPicker = async options => {
        if (options.mode !== 'read' || !await doc.isSameEntry(options.startIn)) throw Error('options');
        return folder;
    };
    await syncLocalFile();
    return await DocumentImages.containsDocument(root, doc);
})().then(done, error => done(String(error)));
'''


def check_offsets(browser, width, out):
    results = browser.execute_script('''
        const [text, original] = arguments;
        function measure(source) {
            loadIntoEditor(source);
            const block = editor.firstElementChild, bounds = block.getBoundingClientRect();
            const frame = block.querySelector('.md-image')?.getBoundingClientRect();
            const cells = [...block.querySelectorAll('.xsf-syllable')].map(e=>e.getBoundingClientRect());
            const line = parseFloat(getComputedStyle(block).lineHeight);
            const first = cells.filter(c=>c.top-bounds.top<2*line).map(c=>Math.round(c.left-bounds.left));
            const overlap = cells.some(c => frame && c.top < frame.bottom && c.bottom > frame.top &&
                c.right > frame.left && c.left < frame.right);
            return {x:frame?.left-bounds.left, y:frame?.top-bounds.top, h:frame?.height,
                first, overlap, line, height:bounds.height, exact:getMarkdown()===source};
        }
        const rows = [], plain = measure(text);
        for (const side of ['left', 'right', 'center']) {
            const token = '@lluna.'+side+'.2';
            for (const [prefix, tail] of [['', ''], ['', ' '+text], ['ka ', ' '+text]]) {
                const base = measure(prefix+token+tail);
                const shifted = measure(prefix+token+'.2'+tail);
                rows.push({side, prefix, standalone:!tail, baseY:base.y, y:shifted.y,
                    dy:shifted.y-base.y, line:shifted.line, contained:shifted.height>=shifted.y+shifted.h-.1,
                    same:Math.abs(base.x-shifted.x)<.1 && Math.abs(base.h-shifted.h)<.1,
                    clear:!shifted.overlap, exact:shifted.exact,
                    full:!!prefix || !tail || JSON.stringify(plain.first)===JSON.stringify(shifted.first)});
            }
        }
        loadIntoEditor(original);
        return rows;
    ''', SAMPLE * 6, DOCUMENT)
    for row in results:
        assert abs(row['dy']-row['line']*2) < .1, (width, row)
        assert all(row[k] for k in ('full', 'contained', 'same', 'clear', 'exact')), (width, row)
    if out:
        browser.execute_script('loadIntoEditor(arguments[0])', '@lluna.right.3.2 ' + SAMPLE * 5)
        browser.save_screenshot(str(out / f'images-offset-{width}.png'))
        browser.execute_script('loadIntoEditor(arguments[0])', DOCUMENT)


def check(url, out):
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--window-size=1280,1450')
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    with webdriver.Chrome(options=options) as browser:
        run = browser.execute_script
        wait = WebDriverWait(browser, 12)
        # Hold the font promise so even a warm local cache exercises the hidden state.
        hold = browser.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {'source': '''
            const loadFace = document.fonts.load.bind(document.fonts);
            const gate = new Promise(resolve => window.releaseFont = resolve);
            document.fonts.load = (...args) => Promise.all([loadFace(...args), gate]).then(([faces]) => faces);
        '''})
        browser.get(url)
        assert run('return getComputedStyle(editor).opacity') == '0'
        run('window.releaseFont()')
        wait.until(lambda _: run('return editor.classList.contains("is-typeset")'))
        assert run('return document.fonts.check(\'48px "XSF Didona"\')')
        browser.execute_cdp_cmd('Page.removeScriptToEvaluateOnNewDocument', hold)
        result = browser.execute_async_script(FILES, DOCUMENT)
        assert result is False, result
        assert run('return getMarkdown()') == DOCUMENT
        assert run('return editor.querySelectorAll(".md-image").length') == 7
        assert not run('return editor.querySelector(".is-ready")')
        browser.find_element(By.CSS_SELECTOR, '.md-image-source').click()
        ready = 'return editor.querySelectorAll(".md-image.is-ready").length === 7'
        wait.until(lambda _: run(ready))
        assert run('return !editor.querySelector(".md-image-source.is-editing")')
        browser.refresh()
        wait.until(lambda _: run(ready))
        wait.until(lambda _: run('return getComputedStyle(editor).opacity') == '1')
        assert run('''
            return matchMedia('(prefers-reduced-motion: reduce)').matches ||
                getComputedStyle(editor).animationName === 'reveal'
        ''')
        assert run('return getMarkdown()') == DOCUMENT
        for width in (1280, 390, 320):
            browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride',
                dict(width=width, height=1450, deviceScaleFactor=1, mobile=width < 700))
            if out:
                out.mkdir(parents=True, exist_ok=True)
                browser.save_screenshot(str(out / f'images-{width}.png'))
            boxes = run('''
                const rect = el => el.getBoundingClientRect();
                return Array.from(editor.querySelectorAll('.md-image'), marker => {
                    const block = marker.closest('div'), bounds = rect(block), box = rect(marker);
                    const style = getComputedStyle(marker);
                    const cells = [...block.querySelectorAll('.xsf-syllable')].map(rect);
                    const touch = cells.filter(c => c.top < box.bottom && c.bottom > box.top);
                    return {x:box.x-bounds.x,y:box.y-bounds.y,w:box.width,h:box.height,
                        padX:2*parseFloat(style.paddingLeft),
                        padY:2*(parseFloat(style.borderTopWidth)+parseFloat(style.paddingTop)),
                        block:bounds.height,span:bounds.width,
                        alongside:touch.length, overlaps:touch.some(c=>c.right>box.left && c.left<box.right)};
                });
            ''')
            print(width, 'px:', [(round(b['w']), round(b['h'])) for b in boxes], flush=True)
            for i, (box, ratio, lines) in enumerate(zip(boxes, [.8,2,.8,2,2,2,1], [3,3,2,2,1,1,1])):
                x, y = box['padX'], box['padY']
                assert abs((box['w']-x)/(box['h']-y) - ratio) < .002, box
                assert abs(box['h'] - min(lines*72, (box['span']-x)/ratio+y)) < .1, box
                expected_x = (box['span']-box['w']) * [0, .5, 1, .5, 1, 0, .5][i]
                assert abs(box['x']-expected_x) < .1 and not box['overlaps'], box
                if i in (0, 2):
                    assert box['alongside'] and box['block'] >= box['h'], box
                elif i != 3:
                    assert abs(box['block']-box['h']) < .1, box
            assert run('return document.documentElement.scrollWidth <= innerWidth')
            check_offsets(browser, width, out)

        browser.execute_cdp_cmd('Emulation.clearDeviceMetricsOverride', {})
        browser.find_elements(By.CSS_SELECTOR, '.md-image')[1].click()
        wait.until(lambda _: run('return !!editor.querySelector(".md-image-source.is-editing")'))
        edit = browser.find_element(By.ID, 'editor')
        edit.send_keys('x')
        assert run('return getMarkdown()') == DOCUMENT.replace('@mar', '@xmar', 1)
        edit.send_keys(Keys.BACKSPACE)
        assert run('return getMarkdown()') == DOCUMENT
        run("loadIntoEditor(''); editor.focus(); restoreCaretPos(editor.firstChild,0)")
        typed = ''
        for ch in '@mar.right.2.1':
            edit.send_keys(ch)
            typed += ch
            assert run('return getMarkdown()') == typed
            assert run('''
                const text = [...editor.querySelectorAll('.md-image-source,.md-image-draft')];
                return text.map(n=>n.textContent).join('') === getMarkdown() && text.every(n =>
                    getComputedStyle(n).fontFamily.includes("Georgia") && n.getBoundingClientRect().width > 0);
            '''), run('return editor.innerHTML')
        edit.send_keys(Keys.ENTER, 'ka')
        assert run('return getMarkdown()') == '@mar.right.2.1\n\nka', run('return editor.innerHTML')
        wait.until(lambda _: run('return !!editor.querySelector(".md-image.is-ready")'))
        assert browser.execute_async_script('''
            const done=arguments[0];
            saveContent().then(()=>fileHandle.getFile()).then(file=>file.text()).then(done);
        ''') == '@mar.right.2.1\n\nka'
        for side in ('left', 'center', 'right'):
            token = '@mar.' + side + '.2'
            run("loadIntoEditor(arguments[0]); editor.focus(); restoreCaretPos(editor.firstChild,arguments[0].length)", token)
            edit.send_keys(Keys.BACKSPACE, '3', Keys.SHIFT + Keys.ENTER)
            edit.send_keys('ka')
            assert run('return getMarkdown()') == token[:-1] + '3\nka', run('return editor.innerHTML')
            run("loadIntoEditor(arguments[0]); editor.focus(); restoreCaretPos(editor.firstChild,arguments[0].length)", token)
            edit.send_keys(' ka')
            assert run('return getMarkdown()') == token + ' ka', run('return editor.innerHTML')
            assert run('return !!editor.querySelector(".md-image.is-ready:not(:has(.is-editing))") && !!editor.querySelector(".xsf-syllable")')
        run(r'''
            loadIntoEditor(''); editor.focus(); restoreCaretPos(editor.firstChild,0);
            const data = new DataTransfer();
            data.setData('text/plain', 'ka\n@mar.left.2\n@lluna.right.3 na\nka');
            editor.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,cancelable:true}));
        ''')
        assert run('return editor.querySelectorAll(".md-image.is-ready").length') == 2, run('return editor.innerHTML')
        assert run('return getActiveBlock() === editor.lastChild && saveCaretPos(getActiveBlock())===2')
        for text, count in [
                ('@missing', 0), ('ka @mar.left.1 na @lluna.right.2 ka', 2),
                ('  @mar   ', 1), ('@mar.left.3  na', 1), ('@mar.right.1\nka', 1),
                ('> @mar.center.2', 1), ('\\ @mar.right.1 ka', 1), ('**@mar**', 1)]:
            run('loadIntoEditor(arguments[0])', text)
            assert run('return getMarkdown()') == text, text
            assert run('return editor.querySelectorAll(".md-image.is-ready").length') == count, text
            if text == '  @mar   ':
                assert run('return editor.firstChild.offsetHeight') == 216
        run("loadIntoEditor('@mar'); images.setIndex()")
        assert run('return !editor.querySelector(".md-image.is-ready") && getMarkdown()==="@mar"')
        browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {
            'features': [{'name': 'prefers-reduced-motion', 'value': 'reduce'}]})
        browser.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': 'document.fonts.load = () => Promise.reject(new Error("test font failure"));'})
        browser.refresh()
        wait.until(lambda _: run('return getComputedStyle(editor).opacity') == '1')
        assert run('return getComputedStyle(editor).animationName') == 'none'
        errors = [log for log in browser.get_log('browser') if log['level'] == 'SEVERE']
        assert not errors, errors
        print('Frames, Latin references, editing, autosave, reload, fade and font fallback OK')


class Handler(SimpleHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass

    def log_message(self, *args):
        pass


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
