"""Check local plates in headless Chrome with real, isolated browser filesystem handles."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread

from PIL import Image
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = 'ilx4\u00e9+stxdxmxt\u00e9\u00f34+skxkrxwa+bx93xta+nx9ta+nxlfi4mxm\u00e9+9.'
PASSAGE = ('i4u\u00e9mmxblxmabxlx4xtinx, xspx4px7a9txk\u00f39trxk\u00f24 8lxfxrusidx. '
           'subin4xku4da8x\u00f1ur\u00f3zlxfunsy2\u00b4xlxkxm5ranjxnxruzitatsxg\u00e9simprxstatxk\u00e87xnitlxznum8r\u00f3zxz7um\u00e8txskxgwa4nix93xspxktaklxlfi4mxm\u00e99t. '
           'pas4\u00e8sm\u00e9s. @xkr\u00f3m.0.2.0')
DOCUMENT = ('@lluna.1.3 ' + SAMPLE * 2 + '\n\n@mar.0.3\n\n' +
            SAMPLE[:8] + ' @lluna.2.2 ' + SAMPLE + '\n\n' +
            'ka @mar.0.2 na\n\n@mar.2.1\n\n@mar.1.1\n\n' +
            '@"cel blau".0.1\n\n' + chr(96) + '@mar' + chr(96) + ' a@mar \\@mar')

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
    async function paint(name, w, h, mime = 'image/png') {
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
        const image = await new Promise(resolve => canvas.toBlob(resolve, mime));
        if (image.type !== mime) throw Error('Wrong image encoding');
        await put(name, image);
    }
    await paint('lluna.PNG', 400, 500);
    await paint('mar.png', 900, 450);
    await paint('cel blau.png', 600, 600);
    await paint('prova.JPEG', 600, 400, 'image/jpeg');
    window.addJpeg = name => paint(name, 600, 400, 'image/jpeg');
    window.showOpenFilePicker = async () => [doc];
    window.showDirectoryPicker = async options => {
        if (options.mode !== 'read' || !await doc.isSameEntry(options.startIn)) throw Error('options');
        return folder;
    };
    await syncLocalFile();
    return await DocumentImages.containsDocument(root, doc);
})().then(done, error => done(String(error)));
'''


def check_jpeg(browser, out):
    run = browser.execute_script
    ready = 'return !!editor.querySelector(".md-image.is-ready")'
    wait = WebDriverWait(browser, 4)
    run("loadIntoEditor('@prova.0.2')")
    wait.until(lambda _: run(ready))
    print('JPEG present at folder selection OK', flush=True)
    name = 'xkr\u00f3m'
    token = '@' + name + '.0.2'
    browser.execute_async_script('window.addJpeg(arguments[0]).then(arguments[1])', name + '.jpg')
    run('loadIntoEditor(arguments[0])', token)
    wait.until(lambda _: run(ready), 'JPG added after selecting the folder')
    assert run('return getMarkdown()') == token
    assert run('''
        const marker=editor.querySelector(".md-image"), box=marker.getBoundingClientRect();
        return marker.title===arguments[0] && Math.abs(box.height-144)<.1 &&
            Math.abs(box.x+box.width/2-editor.getBoundingClientRect().x-editor.clientWidth/2)<.1 &&
            getComputedStyle(marker,"::before").backgroundImage.includes("blob:");
    ''', name + '.jpg')
    if out:
        out.mkdir(parents=True, exist_ok=True)
        browser.find_element(By.CSS_SELECTOR, '.md-image').screenshot(str(out / 'images-jpeg.png'))
    run("loadIntoEditor('@segona.0.2')")
    assert not run(ready)
    browser.execute_async_script('window.addJpeg("segona.JPG").then(arguments[0])')
    run('window.dispatchEvent(new Event("focus"))')
    wait.until(lambda _: run(ready), 'Existing reference after returning from file manager')
    print('JPG added after folder selection and window focus OK', flush=True)


def check_frame_edges(browser, out):
    # The test JPEG is opaque and has no page-background pixels on its edges.
    for scale, lines, stem in [(1, 1, 4), (1.25, 2, 5), (2, 3, 6), (2, 0, 6)]:
        browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride',
            dict(width=720, height=540, deviceScaleFactor=scale, mobile=False))
        x, y, w, h = browser.execute_script('''
            loadIntoEditor(arguments[0]);
            const r = editor.querySelector(".md-image").getBoundingClientRect();
            return [r.x, r.y, r.width, r.height];
        ''', '@xkr\u00f3m.0.' + str(lines))
        shot = Image.open(BytesIO(browser.get_screenshot_as_png())).convert('RGB')
        cx, cy = round((x+w/2)*scale), round((y+h/2)*scale)
        ink = shot.getpixel((cx, round((y+1)*scale)))
        assert ink == (255, 255, 255) and shot.getpixel((0, 0)) == (0, 0, 0), (scale, lines, ink)
        for side, start, step, thickness in [
                ('top', (cx, round(y*scale)-2), (0, 1), 2),
                ('bottom', (cx, round((y+h)*scale)+2), (0, -1), 2),
                ('left', (round(x*scale)-2, cy), (1, 0), stem),
                ('right', (round((x+w)*scale)+2, cy), (-1, 0), stem)]:
            row = [shot.getpixel((start[0]+i*step[0], start[1]+i*step[1])) for i in range(32)]
            first = row.index(ink)
            end = next(i for i in range(first, len(row)) if row[i] != ink)
            # At fractional scales the two edge pixels can mix ink with
            # the page and the photo respectively. Measure their coverage too.
            outside = sum(row[first-1]) / sum(ink)
            photo = sum(row[end+1])
            inside = (sum(row[end])-photo) / (sum(ink)-photo)
            measured = end - first + outside + inside
            assert abs(measured-thickness*scale) <= 1, (scale, lines, side, row)
            assert (0, 0, 0) not in row[end:end+3], (scale, lines, side, row)
        if out and lines == 3:
            browser.save_screenshot(str(out / 'images-frame-2x.png'))
    browser.execute_script('loadIntoEditor(arguments[0])', DOCUMENT)
    print('All four frame edges touch the JPEG at 100%, 125% and 200%')


def check_paragraph(browser, width, out):
    run = browser.execute_script
    short = 'ka na ' * 35 + PASSAGE[PASSAGE.index('@'):]
    for source in (PASSAGE, PASSAGE + '\\', short):
        layout = run('''
            const text=arguments[0];
            loadIntoEditor(text);
            const block=editor.firstElementChild, bounds=block.getBoundingClientRect();
            const marker=block.querySelector('.md-image.is-ready');
            if (!marker) return {missing:true};
            const frame=marker.getBoundingClientRect();
            const cells=[...block.querySelectorAll('.xsf-syllable')].map(e=>e.getBoundingClientRect());
            const rows=[0,1].map(n=>cells.filter(c=>Math.floor((c.top+c.height/2-bounds.top)/72)===n));
            return {top:frame.top-bounds.top,center:(frame.left+frame.right-bounds.left-bounds.right)/2,
                both:rows.every(row=>row.some(c=>c.right<frame.left) && row.some(c=>c.left>frame.right)),
                safe:rows.flat().every(c=>c.right<=frame.left || c.left>=frame.right),
                source:getMarkdown()===text, color:getComputedStyle(block).color,
                width:bounds.width, reserved:getComputedStyle(block,'::before').width};
        ''', source)
        if out and source == PASSAGE:
            browser.save_screenshot(str(out / f'images-passage-{width}.png'))
        assert layout['source'] and layout['color']=='rgb(255, 255, 255)' and layout['safe'], layout
        assert abs(layout['center'])<.1 and abs(layout['top'])<.1, layout
        # A word wider than either side but narrower than a whole line
        # must move intact below the frame. Short words can use both sides.
        if source == short and width >= 390:
            assert layout['both'], layout
    print('Centered passage', width, 'px:', 'two sides' if layout['both'] else 'below frame')
    run('loadIntoEditor(arguments[0])', DOCUMENT)


def check_arguments(browser, out):
    run = browser.execute_script
    ready = 'return document.fonts.check(\'48px "XSF Didona Arguments"\')'
    assert run(ready)
    sample = '@xkr\u00f3m.2.4.-1'
    for source, name, digits in [
            (sample, 'xkr\u00f3m', ['2','4','1']),
            ('@mar.0.0.-0', 'mar', ['0','0','0']),
            ('@"Cel Blau.01".2.12.-3', 'Cel Blau.01', ['2','12','3']),
            ('@foto2.1.4.-', 'foto2', ['1','4']),
            ('@mar.2.4.-2\\', 'mar', ['2','4','2'])]:
        state = run('''
            const source = arguments[0];
            loadIntoEditor(source);
            editor.focus();
            restoreCaretPos(editor.firstChild, source.length);
            updateSyntaxVisibility();
            const name = editor.querySelector('.md-image-name');
            const numbers = [...editor.querySelectorAll('.md-image-number')];
            const style = el => getComputedStyle(el);
            return [getMarkdown(), name.textContent, numbers.map(e=>e.textContent),
                [name,...numbers].every(e=>style(e).fontFamily.includes('Didona Arguments') &&
                    e.getBoundingClientRect().width>0),
                !style(name).fontFeatureSettings.includes('ss01') &&
                    numbers.every(e=>style(e).fontFeatureSettings.includes('ss01')),
                saveCaretPos(editor.firstChild)];
        ''', source)
        assert state == [source, name, digits, True, True, len(source)], state
        if source == sample and out:
            browser.find_element(By.CSS_SELECTOR, '#editor > div').screenshot(str(out / 'images-arguments.png'))
    # Inspect rendered advances, not just CSS declarations. In XSF the
    # decimal zero must show the small s+i, not keyboard key 0 (= ten).
    widths = run('''
        return Array.from('0123456789', digit=>{
            loadIntoEditor('@a.0.'+digit);
            const el=editor.querySelectorAll('.md-image-number')[1];
            return Math.round(1000*el.getBoundingClientRect().width/parseFloat(getComputedStyle(el).fontSize));
        });
    ''')
    assert widths == [289,254,239,271,289,254,239,271,302,254], widths
    run('editor.blur()')
    print('Filename minimes, all ten small numerals and literal Markdown OK', flush=True)


def check_edits(browser):
    run = browser.execute_script
    wait = WebDriverWait(browser, 4)
    edit = browser.find_element(By.ID, 'editor')
    def set_text(text):
        run('loadIntoEditor(arguments[0]);editor.focus();restoreCaretPos(editor.firstChild,arguments[0].length)', text)
    def expect(text):
        assert run('return getMarkdown()') == text, (text, run('return getMarkdown()'))
    def undo():
        edit.send_keys(Keys.CONTROL, 'z', Keys.NULL)
    def redo():
        edit.send_keys(Keys.CONTROL, 'y', Keys.NULL)
    set_text('ka')
    edit.send_keys('na')
    expect('kana')
    undo()
    expect('ka')
    assert run('return saveCaretPos(editor.firstChild)') == 2
    redo()
    expect('kana')
    edit.send_keys(Keys.SHIFT, Keys.ENTER, Keys.NULL)
    expect('kana\n')
    undo()
    expect('kana')
    edit.send_keys(Keys.CONTROL, Keys.SHIFT, 'z', Keys.NULL)
    expect('kana\n')
    assert run('return editor.lastChild.hasAttribute("data-soft-line")')
    undo()
    edit.send_keys('x')
    redo()
    expect('kanax')
    set_text('ka')
    run(r'''
        const data = new DataTransfer();
        data.setData('text/plain', 'na\n@mar.1.1\nna');
        editor.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,cancelable:true}));
    ''')
    pasted = run('return getMarkdown()')
    assert pasted.startswith('kana') and '@mar.1.1' in pasted
    undo()
    expect('ka')
    redo()
    expect(pasted)
    set_text(PASSAGE)
    run('''
        const s=editor.querySelector('.md-image-source');
        getSelection().setBaseAndExtent(s,s.childNodes.length,s,0);
    ''')
    selected = 'return !!editor.querySelector(".md-image-source.is-editing")'
    wait.until(lambda _: run(selected))
    assert run('return getComputedStyle(editor.querySelector(".md-image"),"::before").content') == 'none'
    edit.send_keys('na')
    expect(PASSAGE.split('@')[0]+'na')
    undo()
    expect(PASSAGE)
    assert run('return getSelection().toString()') == '@xkr\u00f3m.0.2.0'
    assert run('return getSelection().direction === "backward"')
    assert run(selected)
    run('restoreCaretPos(editor.firstChild, 0)')
    assert run(selected)
    run('editor.blur()')
    wait.until(lambda _: not run(selected))
    assert run('return !!editor.querySelector(".wrap-image")')
    wait.until(lambda _: run('return localStorage.getItem(STORAGE_KEY)') == PASSAGE)
    wait.until(lambda _: browser.execute_async_script('fileHandle.getFile().then(f=>f.text()).then(arguments[0])') == PASSAGE)
    mixed = 'ka\nna\n\n'+PASSAGE
    run('loadIntoEditor(arguments[0]);editor.focus()', mixed)
    edit.send_keys(Keys.CONTROL, 'a', Keys.NULL)
    wait.until(lambda _: run(selected))
    edit.send_keys(Keys.BACKSPACE)
    expect('')
    undo()
    expect(mixed)
    redo()
    expect('')
    edit.send_keys('na')
    expect('na')
    undo()
    expect('')
    undo()
    expect(mixed)
    edit.send_keys(Keys.CONTROL, 'a', Keys.NULL)
    edit.send_keys('na')
    expect('na')
    undo()
    expect(mixed)
    edit.send_keys(Keys.CONTROL, 'a', Keys.NULL)
    run(r'''
        const data = new DataTransfer();
        data.setData('text/plain', 'ki\n@mar.1.1\n\nnu');
        editor.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,cancelable:true}));
    ''')
    expect('ki\n@mar.1.1\n\nnu')
    undo()
    expect(mixed)
    set_text('ka')
    edit.send_keys(Keys.ENTER, 'na')
    expect('ka\n\nna')
    undo()
    expect('ka\n\n')
    undo()
    expect('ka')
    edit.send_keys('--')
    expect('ka\u2014')
    undo()
    expect('ka-')
    run('editor.dispatchEvent(new InputEvent("beforeinput",{inputType:"historyRedo",cancelable:true}))')
    expect('ka\u2014')
    set_text('nou')
    undo()
    expect('nou')
    print('Undo/redo, selection, multiline paste, source, autosave and reset OK', flush=True)


def check_full_width(browser, width, out):
    results = browser.execute_script('''
        const text = arguments[0], rows = [];
        for (const skip of [0, 2]) for (const side of [0, 1, 2]) {
            const source = '@xkr\u00f3m.'+side+'.0'+(skip ? '.2 '+text : '');
            loadIntoEditor(source);
            const block = editor.firstElementChild, bounds = block.getBoundingClientRect();
            const marker = block.querySelector('.md-image'), box = marker.getBoundingClientRect();
            const frame = getComputedStyle(marker);
            const photo = getComputedStyle(marker, '::before');
            const overlap = [...block.querySelectorAll('.xsf-syllable')].some(cell => {
                const c = cell.getBoundingClientRect();
                return c.top < box.bottom && c.bottom > box.top;
            });
            rows.push({side, left:box.left-bounds.left, right:box.right-bounds.right,
                top:box.top-bounds.top, offset:skip*parseFloat(frame.lineHeight), overlap,
                ratio:parseFloat(photo.width)/parseFloat(photo.height), exact:getMarkdown()===source});
        }
        return rows;
    ''', SAMPLE * 4)
    for row in results:
        assert abs(row['left']) < .1 and abs(row['right']) < .1, (width, row)
        assert abs(row['top']-row['offset']) < .1 and abs(row['ratio']-1.5) < .002, (width, row)
        assert not row['overlap'] and row['exact'], (width, row)
    if out:
        browser.save_screenshot(str(out / f'images-full-{width}.png'))
    browser.execute_script('loadIntoEditor(arguments[0])', DOCUMENT)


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
        for (const side of [1, 2, 0]) {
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
        browser.execute_script('loadIntoEditor(arguments[0])', '@lluna.2.3.2 ' + SAMPLE * 5)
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
        run('editor.blur()')
        assert run('return !editor.querySelector(".md-image-source.is-editing")')
        check_jpeg(browser, out)
        browser.refresh()
        wait.until(lambda _: run(ready))
        wait.until(lambda _: run('return getComputedStyle(editor).opacity') == '1')
        assert run('''
            return matchMedia('(prefers-reduced-motion: reduce)').matches ||
                getComputedStyle(editor).animationName === 'reveal'
        ''')
        assert run('return getMarkdown()') == DOCUMENT
        run("loadIntoEditor('@xkr\u00f3m.0.2')")
        wait.until(lambda _: run('return !!editor.querySelector(".md-image.is-ready")'))
        run('loadIntoEditor(arguments[0])', DOCUMENT)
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
            check_full_width(browser, width, out)
            check_paragraph(browser, width, out)

        check_frame_edges(browser, out)
        browser.execute_cdp_cmd('Emulation.clearDeviceMetricsOverride', {})
        check_arguments(browser, out)
        check_edits(browser)
        run('loadIntoEditor(arguments[0])', DOCUMENT)
        browser.find_elements(By.CSS_SELECTOR, '.md-image')[1].click()
        wait.until(lambda _: run('return !!editor.querySelector(".md-image-source.is-editing")'))
        edit = browser.find_element(By.ID, 'editor')
        edit.send_keys('x')
        assert run('return getMarkdown()') == DOCUMENT.replace('@mar', '@xmar', 1)
        edit.send_keys(Keys.BACKSPACE)
        assert run('return getMarkdown()') == DOCUMENT
        run("loadIntoEditor(''); editor.focus(); restoreCaretPos(editor.firstChild,0)")
        typed = ''
        for ch in '@mar.2.2.-1':
            edit.send_keys(ch)
            typed += ch
            assert run('return getMarkdown()') == typed
            assert run('''
                const text = [...editor.querySelectorAll('.md-image-source,.md-image-draft')];
                return text.map(n=>n.textContent).join('') === getMarkdown() && text.every(n =>
                    getComputedStyle(n).fontFamily.includes("Georgia") && n.getBoundingClientRect().width > 0);
            '''), run('return editor.innerHTML')
        edit.send_keys(Keys.ENTER, 'ka')
        assert run('return getMarkdown()') == '@mar.2.2.-1\n\nka', run('return editor.innerHTML')
        wait.until(lambda _: run('return !!editor.querySelector(".md-image.is-ready")'))
        assert browser.execute_async_script('''
            const done=arguments[0];
            saveContent().then(()=>fileHandle.getFile()).then(file=>file.text()).then(done);
        ''') == '@mar.2.2.-1\n\nka'
        for side in ('1', '0', '2'):
            token = '@mar.' + side + '.2'
            run("loadIntoEditor(arguments[0]); editor.focus(); restoreCaretPos(editor.firstChild,arguments[0].length)", token)
            edit.send_keys(Keys.BACKSPACE, '3', Keys.SHIFT + Keys.ENTER)
            edit.send_keys('ka')
            assert run('return getMarkdown()') == token[:-1] + '3\nka', run('return editor.innerHTML')
            run("loadIntoEditor(arguments[0]); editor.focus(); restoreCaretPos(editor.firstChild,arguments[0].length)", token)
            edit.send_keys(' ka')
            assert run('return getMarkdown()') == token + ' ka', run('return editor.innerHTML')
            assert run('return !!editor.querySelector(".md-image-source.is-editing") && !!editor.querySelector(".xsf-syllable")')
            edit.send_keys(Keys.ENTER, 'na')
            wait.until(lambda _: run('return !!editor.querySelector(".md-image.is-ready:not(:has(.is-editing))")'))
        run(r'''
            loadIntoEditor('@lluna.1.1 ka @mar.2.1\n\nka @lluna.1.1');
            editor.focus();restoreCaretPos(editor.firstChild,12);
        ''')
        wait.until(lambda _: run('return editor.querySelectorAll(".md-image-source.is-editing").length') == 2)
        assert run('return !editor.firstChild.matches(".wrap-image") && editor.lastChild.matches(".wrap-image")')
        run('restoreCaretPos(editor.lastChild,1)')
        wait.until(lambda _: run('return editor.querySelectorAll(".md-image-source.is-editing").length') == 1)
        assert run('return !editor.firstChild.querySelector(".is-editing") && !editor.lastChild.matches(".wrap-image")')
        run(r'''
            loadIntoEditor(''); editor.focus(); restoreCaretPos(editor.firstChild,0);
            const data = new DataTransfer();
            data.setData('text/plain', 'ka\n@mar.1.2\n@lluna.2.3 na\nka');
            editor.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,cancelable:true}));
        ''')
        assert run('return editor.querySelectorAll(".md-image.is-ready").length') == 2, run('return editor.innerHTML')
        assert run('return getActiveBlock() === editor.lastChild && saveCaretPos(getActiveBlock())===2')
        run('editor.blur()')
        for text, count in [
                ('@missing', 0), ('ka @mar.1.1 na @lluna.2.2 ka', 2),
                ('  @mar   ', 1), ('@mar.1.3  na', 1), ('@mar.2.1\nka', 1),
                ('@mar.left.1 @mar.right.2 @mar.center.3', 0),
                ('> @mar.0.2', 1), ('\\ @mar.2.1 ka', 1), ('**@mar**', 1)]:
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
        print('Frames, argument styles, editing, autosave, reload, fade and font fallback OK')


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
