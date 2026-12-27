// Builds the GCMIB 2027 abstract in the layout of ICLBM's abstract_template.pdf.
const fs = require('fs');
const path = require('path');
const { Document, Packer, Paragraph, TextRun, AlignmentType, BorderStyle, Footer, PageNumber } = require('docx');

const PAPER = process.argv[2];                       // .../7_gcmib_paper
const OUT = process.argv[3];
// numbers from the analysis, and the abstract and keywords from main.tex, so the two never disagree
const nums = Object.fromEntries(fs.readFileSync(path.join(PAPER, 'tables/numbers.csv'), 'utf8').trim().split(/\r?\n/).slice(1)
  .map(l => { const i = l.indexOf(','); return [l.slice(0, i), l.slice(i + 1).replace(/^"|"$/g, '')]; }));
const tex = fs.readFileSync(path.join(PAPER, 'paper/main.tex'), 'utf8');
const clean = s => s.replace(/\\V\{(\w+)\}/g, (_, k) => { if (!(k in nums)) throw new Error('missing ' + k); return nums[k]; })
  .replace(/\$\\kappa\$/g, '\u03ba').replace(/\\%/g, '%').replace(/--/g, '\u2013').replace(/\\\$/g, '$').replace(/~/g, ' ').replace(/\s+/g, ' ').trim();
const abstract = clean(tex.split('\\begin{abstract}')[1].split('\\end{abstract}')[0]);
const keywords = clean(tex.split('\\begin{IEEEkeywords}')[1].split('\\end{IEEEkeywords}')[0]).replace(/\.$/, '');
const title = clean(tex.match(/\\title\{([\s\S]*?)\}\r?\n/)[1]);
console.log('words:', abstract.split(' ').length);

const TNR = 'Times New Roman', CAL = 'Calibri';
const sup = (t, o = {}) => new TextRun({ text: t, superScript: true, ...o });
const rule = { bottom: { style: BorderStyle.SINGLE, size: 6, color: '808080', space: 6 } };

const doc = new Document({
  styles: { default: { document: { run: { font: TNR, size: 18 } } } },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], font: TNR, size: 16, bold: true })] })] }) },
    children: [
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 200 },
        children: [new TextRun({ text: title, font: TNR, size: 28, bold: true })] }),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [
        sup('1', { font: CAL, size: 20, bold: true }), new TextRun({ text: 'KHALID KHURSHID SIDDIQUI, ', font: CAL, size: 20, bold: true }),
        sup('2', { font: CAL, size: 20, bold: true }), new TextRun({ text: 'JAWAID ABDUL GHANI', font: CAL, size: 20, bold: true })] }),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [
        sup('1,2', { font: CAL, size: 18 }), new TextRun({ text: 'Al-Ghazali University, Karachi, Pakistan', font: CAL, size: 18 })] }),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, border: rule, children: [
        new TextRun({ text: 'Email: ', font: CAL, size: 18 }), sup('1', { font: CAL, size: 18 }),
        new TextRun({ text: 'khalid.siddiqui@agu.edu.pk', font: CAL, size: 18 })] }),
      new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { before: 200, after: 200, line: 240 }, children: [
        new TextRun({ text: 'Abstract: ', bold: true }), new TextRun({ text: abstract })] }),
      new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, border: rule, children: [
        new TextRun({ text: 'Keywords', bold: true }), new TextRun({ text: ': ' + keywords + '.' })] }),
    ],
  }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(OUT, b); console.log('wrote', OUT); });
