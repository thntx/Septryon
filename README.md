# Sèptryón

A lightweight, serverless, distraction-free Markdown editor built for seamless auto-saving and instant deployment on **GitHub Pages**.

Repository: [thntx/Septryon](https://github.com/thntx/Septryon). The application
name keeps its accents; the GitHub repository name uses ASCII characters.

The editor uses the bundled XSF Didona 2.006 font, with XSF ligatures and kerning enabled.
The default text size is 3rem (48px at the standard browser setting). Headings are
larger than body text without automatic bold. Markdown delimiters take up no space
until the caret enters the formatted fragment or moves to the block prefix, where
they appear in a smaller monospace font. Saving retains the original Markdown.
Font checksums are in `fonts/manifest.json`.

The editor waits for Didona before fading in, including on an empty page.
Reduced-motion settings skip the animation. If the font fails to load, the
editor remains usable with the fallback font.

### Undo and redo

Ctrl+Z undoes an edit. Ctrl+Y or Ctrl+Shift+Z redoes it. On macOS, use
Command instead of Ctrl. The editor keeps up to 150 changes for the current
document in memory, grouping adjacent keystrokes. Undo restores the Markdown,
compact breaks, selection and scroll position. Restored changes are autosaved.
Opening another document or reloading the page clears this history.

### Tab icon

The blank tab title sits between two crosses. The favicon mirrors Chrome's
actual close-button raster; the [original screenshot crop](icons/chrome-close-reference.png)
and its [transparent mirror](icons/tab-reference.png) are available separately.
The unmirrored native button is also available as a transparent PNG for
[dark](icons/chrome-close-dark.png) and [light](icons/chrome-close-light.png) Chrome.
The site selects static light/dark icons and compensates for Chrome's second
resize at 125%, 150% and 175%. It cannot read a custom browser theme.

On Windows, run `python tools/tab_favicon.py` to compare both crosses in the
native Chrome tab strip at five display scales. Use `--vertical` for vertical
tabs, `--published` for Pages, or `--write` to rebuild the icons. This needs
Chrome, Selenium, Pillow, NumPy and pywin32; it only captures a temporary test
profile. Chrome uses a [vector close button](https://github.com/chromium/chromium/blob/158.0.8127.37/chrome/browser/ui/views/tabs/tab/tab_close_button.cc),
not a stock PNG. See the [Chromium license](icons/LICENSE.chromium).

### Line modifiers

- `| Text` centers the line, including any lines it wraps onto.
- `¬ Text` keeps the text on one line and scales the font size up or down to
  fill the space between the margins. Revealed syntax markers share that space
  while editing.
- `\ Text` justifies the entire fragment on one line at the current font size.
  It adjusts word spacing or, when there are no word spaces, letter spacing.
  Minimes are spaced individually. If ligatures prevent the browser from
  filling the line, the editor uses whole syllables instead. If tighter spacing cannot make the line
  fit, the editor compresses it horizontally while preserving the text height.

Put a space after the modifier. It goes at the start of the line or immediately
after a block prefix, as in `# | Title` or `> ¬ Quotation`.

Press Enter to start a new paragraph, or Shift+Enter for a compact line break
without paragraph spacing. Compact breaks use a single newline in the saved
Markdown; separate paragraphs use a blank line.

### Local images

Open the document with Ctrl+Q, then write an image name without its extension.
Click the first underlined reference to select the document's folder. The editor
checks that the selected folder contains the actual open file, not just another
file with its name. Folder access is read-only and remembered while the browser
allows it. Without a directory picker, select the image files together with the
document or click the reference to select the images separately.

Use `@name.position.height.offset`. Omit trailing fields for defaults of
center (0), three lines and no offset. Position is numeric only: 0 centers,
1 aligns left, 2 aligns right. Older word-based options are now plain text.

- `@mar` centers `mar.png` in a frame three lines high.
- `@mar.1.2` or `@mar.2.4` places the frame against the corresponding
  margin. Text flows alongside it within the paragraph.
- `@mar.0.2` centers the image. A single image in a paragraph is positioned
  from the first line even if its reference is at the end. Text flows across
  both sides in reading order, continuing below if the columns are too narrow
  for whole words. By itself on a line, the image reserves a separate block.
- `@mar.0.0` sets the height to zero, fitting the outer frame to both
  text margins. The image height follows its aspect ratio.
- `@mar.2.3.2` places a three-line frame on the right, two lines below
  the start of the paragraph. Text can fill those lines at full width. On a
  line of its own, the extra lines stay blank.
- `@mar.2.4.-0` aligns the bottom of a four-line frame with the last line.
  `@mar.2.4.-1` leaves one line of text below the frame, `-2` leaves two, etc.
  A plain `0` still means the top. End offsets use the wrapped text and
  stop at the start of the paragraph if it is too short.
- `@"cel de nit".2.3` supports spaces or dots in a filename. Code spans
  and escaped references such as `\@mar` stay literal.

The page is black, with white text and frames. The photo meets all four
edges of the frame, with 4-6 px vertical strokes
and 2 px horizontal rules. The frame scales down to fit the column without
cropping or stretching the image. The gutter between text and frame is
4% of the text column, capped at 20 CSS pixels. Entering a paragraph or
selecting across it shows all its references without reserving image space.
Filenames use Didona minimes. Each decimal option digit uses a small XSF
numeral, including zero. The same digit inside a filename stays a minime.
The @, dots and minus signs remain literal. Frames return when you leave
the paragraph. Only the original reference
is saved; files stay on the device. Missing references remain visible and
clickable. The editor checks the linked folder again for unresolved images
after typing and on return to the tab. Names are case-insensitive; when a
basename occurs more than once, the lookup order is PNG, WebP, JPG, JPEG,
JFIF, JPE, AVIF, GIF, SVG, BMP. Subfolders are not searched.

The bundled `fonts/XSF-Didona-Arguments.woff2` is separate from the main
font. In the parent XSF workspace run `python tools/build_image_arguments.py`
from this repository to rebuild it from Didona and the small numeral paths
in `../vectors`. The `ss01` feature switches digits to those outlines without
adding control characters to the Markdown.

### Heading navigation

Hold Alt and press a digit to go to that `##` heading when you release the
digit. For the twelfth heading, hold Alt and 1, then press and release 2.
Alt+Up and Alt+Down go to the previous or next `##` relative to the current
scroll position when you release the arrow key. The heading appears near
the top of the viewport with the preceding text above the visible area.
The caret and selection stay where they were.

### XSF Line Wrapping

Normal lines wrap only at single visible spaces. A double space is a zero-width
mode reset, not a break. Punctuation, hyphens and inline Markdown do not split
a word. A word that fits a full line moves intact to the next available line,
even if the remaining space beside an image is too narrow.

Only a word wider than the full text column can wrap at syllable boundaries.
This is measured after font shaping and recalculated as the column changes.
The fallback never breaks directly before or after a double-space reset.
No spaces, hyphens or invisible characters are added to the document.
`xsf-syllables.js` remains available for independent use via
`XSFSyllables.segment(text)` and does not require the original Catalan words.

The segmenter uses XSF's explicit vowel nuclei (`a e i o u x`), semivowels
(`y w 6 2`), codas and Catalan complex onsets. Two written vowels remain a hiatus;
it does not guess a diphthong from Catalan spelling. Tonic `+`, quality accents,
gemination markers and punctuation stay attached. Word boundaries cannot be
recovered uniquely after spaces have been removed: this is conservative phonetic
resyllabification, not restoration of the original words or their morphology.

Every candidate break is checked against the font's actual composition rules:
CV-first, then VC, in KIB, BKK and KTB. A syllable boundary
inside a ligature is suppressed, keeping adjacent syllables together. Minimes,
mode switches, double-space resets and numeral multipliers are also protected.
The opening brace (`{`) starts the unligated minimes mode; the closing brace
(`}`) starts the base-32 numeral mode. Documents using the previous assignment
keep their original source; update the brace controls in those documents as needed.

The rendered groups are ordinary inline spans with non-wrapping contents. CSS
allows wrapping between them while keeping shaping continuous across element
boundaries. This preserves kerning and persistent font modes, unlike `<wbr>` in
the tested browser. `paragraph-layout.js` measures each line after shaping.
It preserves native justification where it fills the column and distributes
any remaining space between words (or protected groups in an oversized word). Each side of a centered
frame is justified independently. The final line stays natural unless explicitly
justified. Double spaces retain the font's zero-width reset.

Automatic wrapping keeps `<` with the following syllable and `>` with the
preceding one, including across double-space resets and inline Markdown.
A single ASCII space permits a break; the text inside the brackets still wraps.

References: [IEC syllabification](https://giec.iec.cat/textgramatica/codi/2.2),
[IEC vowels and glides](https://giec.iec.cat/textgramatica/codi/2.5),
[CSS shaping across element boundaries](https://www.w3.org/TR/css-text-3/#boundary-shaping).

Run the dependency-free unit tests with `node --test`. Run
`python tools/check_images.py` with Selenium, Chrome and Pillow to check local image
rendering, file linking, editing and persistence in a temporary browser
profile. Run `python tools/check_margins.py` for line edges, visible ink,
offsets from both ends, caret hit testing and font shaping across reflows.
Add `--published` for Pages or `--out PATH` for screenshots.
The parent XSF workspace also keeps `vectors/check_typer_syllables.py` (real
HarfBuzz cluster checks) and `vectors/check_typer_wrapping.py` (browser layout,
font modes, editing, IME, selection, formatting, autosave and mobile checks).

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Status](https://img.shields.io/badge/status-active-brightgreen.svg)

---

## ✨ Features

- ⚡ **100% Serverless**: No Node.js backend required. Runs directly in any modern browser.
- 💾 **Real-Time Auto-Save (`localStorage`)**: Automatically saves your document to `localStorage` 500ms after you stop typing.
- 📁 **Direct Local File Auto-Save (File System Access API)**: Link your document to a local `.md` file on your computer and automatically save changes directly to your disk in real time.
- 🎨 **Live Markdown Formatting**: Real-time styling for headers (`#`), blockquotes (`>`), lists (`-`, `*`, `1.`), bold (`**`), italic (`*`), code (`` ` ``), and strikethrough (`~~`) without jumping caret position.
- 📊 **Live Document Statistics**: Real-time word and character counter in the header.
- ⬇️ **Import & Export**: Open existing `.md` files or download your notes anytime with a single click.
- 🌙 **Distraction-Free Dark Mode**: Clean, accessible, modern typography tuned for focused writing.

---

## 🚀 Live Demo

Access the live web application here:  
👉 **[https://thntx.github.io/Septryon/](https://thntx.github.io/Septryon/)**

---

## 💻 How It Works

### Auto-Saving Modes

1. **`localStorage` (Default)**:
   Every keystroke triggers a debounced (500ms) save to your browser's local storage. Your content persists across page reloads and browser sessions.

2. **Local File Link (File System Access API)**:
   Press Ctrl+Q to select a local Markdown or text file. When linked, every auto-save updates it on your hard drive in browsers supporting the File System Access API.

---

## 🛠️ Local Development & Deployment

### Running Locally
Since the application is purely static HTML, CSS, and JavaScript, you can open `index.html` directly in your browser or serve it using any static web server:

```bash
# Using python
python -m http.server 8000

# Or using npx
npx serve .
```

### Deploying to GitHub Pages

1. Push your changes to the `main` branch:
   ```bash
   git add .
   git commit -m "Update README and project documentation"
   git push origin main
   ```
2. In your GitHub repository settings, navigate to **Settings** > **Pages**.
3. Under **Build and deployment**, select `Deploy from a branch` and set the branch to `main` and path to `/ (root)`.

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
