const test = require('node:test');
const assert = require('node:assert/strict');
const { references, imageIndex, containsDocument } = require('./document-images.js');

test('references keep punctuation and source positions, with independent defaults', () => {
    const text = '(@cel), @mar.left.2, @nit.right @muntanya.12. @cel.center.1';
    const refs = [...references(text)];
    assert.deepEqual(refs.map(({ name, side, lines }) => [name, side, lines]), [
        ['cel', 'center', 3], ['mar', 'left', 2], ['nit', 'right', 3],
        ['muntanya', 'center', 12], ['cel', 'center', 1]
    ]);
    for (const { index, source } of refs) assert.equal(text.slice(index, index + source.length), source);
    assert.ok(refs.every(ref => ref.offset === 0));
});

test('optional offset follows the height and counts whole lines', () => {
    const text = '@mar.left.3.2, @"la nit.01".right.1.0 @cel.center.2.10. @a.2.5';
    const refs = [...references(text)];
    assert.deepEqual(refs.map(({name, side, lines, offset}) => [name, side, lines, offset]), [
        ['mar', 'left', 3, 2], ['la nit.01', 'right', 1, 0],
        ['cel', 'center', 2, 10], ['a', 'center', 2, 5]
    ]);
});

test('Unicode names and quoted names are literal', () => {
    const text = '@S\u00e8ptry\u00f3n-2_A @"la nit.01".right.4';
    assert.deepEqual([...references(text)].map(ref => ref.name), ['S\u00e8ptry\u00f3n-2_A', 'la nit.01']);
});

test('draft tokens remain intact for Latin rendering, but cannot load files', () => {
    for (const token of ['@', '@"cel de', '@mar.r', '@mar.righ', '@mar.left.0']) {
        assert.deepEqual([...references(token)], []);
        assert.deepEqual([...references(token, true)], [{source: token, index: 0}]);
    }
    assert.deepEqual([...references('a@mar \\@mar', true)], []);
});

test('ignore mail, escapes, paths, extensions and invalid sizes, without matching a prefix', () => {
    for (const literal of ['a@b.cat', 'a+test@nom', '\\@escapada', '@../file', '@"../file"',
        '@foo/bar', '@foo\\bar', '@foo.jpg', '@a.left.0', '@a.-2', '@a.2.-1', '@a.right.1xx',
        '@a.left.2.1.5', '@a.2.9999999999999999999', '@a.center.2.x',
        '@a.9999999999999999999', '@x.middle.3', '@@nom']) {
        assert.deepEqual([...references(literal)], [], literal);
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
