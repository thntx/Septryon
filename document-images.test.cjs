const test = require('node:test');
const assert = require('node:assert/strict');
const { references, imageIndex, containsDocument } = require('./document-images.js');

test('references keep punctuation and source positions, with independent defaults', () => {
    const text = '(@cel), @mar.1.2, @nit.2 @muntanya.0.12. @cel.0.1';
    const refs = [...references(text)];
    assert.deepEqual(refs.map(({ name, side, lines }) => [name, side, lines]), [
        ['cel', 'center', 3], ['mar', 'left', 2], ['nit', 'right', 3],
        ['muntanya', 'center', 12], ['cel', 'center', 1]
    ]);
    for (const { index, source } of refs) assert.equal(text.slice(index, index + source.length), source);
    assert.ok(refs.every(ref => ref.offset === 0));
});

test('only the final option can count backwards, including negative zero', () => {
    const refs = [...references('@a.2.4.0 @a.2.4.-0 @a.2.4.-1 @a.0.0.-12')];
    assert.deepEqual(refs.map(ref => ref.offset), [0, -0, -1, -12]);
});

test('optional offset follows the height and counts whole lines', () => {
    const text = '@mar.1.3.2, @"la nit.01".2.1.0 @cel.0.2.10. @a.2.5';
    const refs = [...references(text)];
    assert.deepEqual(refs.map(({name, side, lines, offset}) => [name, side, lines, offset]), [
        ['mar', 'left', 3, 2], ['la nit.01', 'right', 1, 0],
        ['cel', 'center', 2, 10], ['a', 'right', 5, 0]
    ]);
});

test('zero height fills the column; zero position alone keeps the default height', () => {
    const refs = [...references('@a.0 @a.0.0 @a.1.0.2 @a.2.0')];
    assert.deepEqual(refs.map(({side, lines, offset}) => [side, lines, offset]), [
        ['center', 3, 0], ['center', 0, 0], ['left', 0, 2], ['right', 0, 0]
    ]);
});

test('a trailing line break does not turn a reference into a path', () => {
    const [image] = [...references('ka @xkr\u00f3m.0.2.0\\')];
    assert.equal(image.name, 'xkr\u00f3m');
    assert.equal(image.side, 'center');
    assert.equal(image.lines, 2);
    assert.equal(image.offset, 0);
    assert.deepEqual([...references('@mar\\subfolder')], []);
});

test('Unicode names and quoted names are literal', () => {
    const text = '@S\u00e8ptry\u00f3n-2_A @"la nit.01".2.4';
    assert.deepEqual([...references(text)].map(ref => ref.name), ['S\u00e8ptry\u00f3n-2_A', 'la nit.01']);
});

test('draft tokens remain intact for Latin rendering, but cannot load files', () => {
    for (const token of ['@', '@"cel de', '@mar.3', '@mar.left.0', '@mar.right', '@mar.center.2']) {
        assert.deepEqual([...references(token)], []);
        assert.deepEqual([...references(token, true)], [{source: token, index: 0}]);
    }
    assert.deepEqual([...references('a@mar \\@mar', true)], []);
});

test('ignore mail, escapes, paths, extensions and invalid sizes, without matching a prefix', () => {
    for (const literal of ['a@b.cat', 'a+test@nom', '\\@escapada', '@../file', '@"../file"',
        '@foo/bar', '@foo\\bar', '@foo.jpg', '@a.left.0', '@a.-2', '@a.2.-1', '@a.2.1xx',
        '@a.0.2.1.5', '@a.2.9999999999999999999', '@a.0.2.x', '@a.2.3.--1',
        '@a.9999999999999999999', '@x.middle.3', '@@nom']) {
        assert.deepEqual([...references(literal)], [], literal);
    }
});

test('accented JPEG references match decomposed names and uppercase extensions', async () => {
    const [ref] = [...references('@xkr\u00f3m.0.2')];
    for (const ext of ['jpg', 'JPEG', 'JPG', 'jfif', 'jpe']) {
        const entry = {name: 'XKRO\u0301M.' + ext};
        const index = await imageIndex([entry]);
        assert.equal(index.get(ref.name).entry, entry);
    }
});

test('only direct image files are indexed; case, normalization and duplicate extensions are predictable', async () => {
    const files = ['a.jpg', 'a.PNG', 'a.txt', 'e\u0301s.AVIF', 'b.svg'].map(name => ({ name }));
    files.push({ name: 'c.png', kind: 'directory' });
    for (const order of [files, [...files].reverse()]) {
        const index = await imageIndex(order);
        assert.equal(index.size, 3);
        assert.equal(index.get('a').entry.name, 'a.PNG');
        assert.equal(index.get('\u00e9s').entry.name, 'e\u0301s.AVIF');
    }
});

test('a document in another directory is not the selected file even with the same name', async () => {
    const doc = { name: 'text.md' };
    const folder = { getFileHandle: async () => ({ isSameEntry: async file => file === doc }) };
    assert.equal(await containsDocument(folder, doc), true);
    assert.equal(await containsDocument(folder, { ...doc }), false);
    assert.equal(await containsDocument({ getFileHandle: async () => { throw Error(); } }, doc), false);
});
