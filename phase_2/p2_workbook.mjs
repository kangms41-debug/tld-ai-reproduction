import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const folder = process.argv[2];
if (!folder) throw new Error('Pass the local output folder from p2_analyze.py');
const tables = JSON.parse(await fs.readFile(path.join(folder, 'p2_tables.json'), 'utf8'));
const wb = Workbook.create();

for (const [name, rows] of Object.entries(tables)) {
  const sheet = wb.worksheets.add(name);
  sheet.showGridLines = false;
  const width = rows[0].length;
  const title = sheet.getRangeByIndexes(1, 1, 1, width);
  title.format.borders = { bottom: { style: 'thin', color: '#BDD1DE' } };
  sheet.getRange('A2').values = [['x']];
  sheet.getRange('A2').format.font.color = '#9FB2C0';
  sheet.getRange('A2').format.columnWidth = 2.83203125;
  sheet.getRange('B2').values = [[name === '재검증' ? 'Phase 2 · 1회차 TLD 재검증' : 'Phase 2 · ' + name]];
  sheet.getRange('B2').format.font = { name: 'Helvetica Neue', size: 14, bold: true, color: '#233B50' };
  sheet.getRange('B2').format.rowHeight = 23;
  sheet.getRange('B3').values = [[name]];
  sheet.getRange('B3').format.font = { name: 'Helvetica Neue', size: 10, color: '#336B87' };

  const data = sheet.getRangeByIndexes(4, 1, rows.length, width);
  data.values = rows;
  data.format.font = { name: 'Helvetica Neue', size: 10, color: '#233B50' };
  data.format.verticalAlignment = 'center';
  data.format.rowHeight = 16;
  const header = sheet.getRangeByIndexes(4, 1, 1, width);
  header.format.fill = '#233B50';
  header.format.font = { name: 'Helvetica Neue', size: 10, bold: true, color: '#FFFFFF' };
  header.format.horizontalAlignment = 'center';
  header.format.rowHeight = 21;
  for (let j = 0; j < width; j++) {
    const body = rows.slice(1).map(row => row[j]);
    const length = value => typeof value === 'string'
      ? [...value].reduce((total, c) => total + (c.codePointAt(0) > 255 ? 1.75 : 1), 0)
      : 0;
    const longest = Math.max(17, length(rows[0][j]), ...body.map(length));
    const column = sheet.getRangeByIndexes(4, j + 1, rows.length, 1);
    column.format.columnWidthPx = Math.min(420, Math.ceil(longest * 7 + 15));
    if (longest * 7 + 15 > 420) {
      column.format.wrapText = true;
      body.forEach((value, index) => {
        if (length(value) > 54) sheet.getCell(index + 5, j + 1).format.rowHeight = 35;
      });
    }
    if (body.some(value => typeof value === 'number')) {
      const label = rows[0][j];
      const fmt = /^n$|건$/.test(label) ? '0' : (label.includes('p') || label.includes('P1 공개') ? '0.0000E+00' : '0.0000');
      sheet.getRangeByIndexes(5, j + 1, body.length, 1).setNumberFormat(fmt);
    }
  }
  if (rows.length > 15) sheet.freezePanes.freezeRows(5);
}
wb.worksheets.getItem('3σ 참고값').getRange('C6:D9').formulas =
  [6,7,8,9].map(row => [`=3*'배경 통계'!E${row}`, `='배경 통계'!D${row}+C${row}`]);
wb.worksheets.getItem('3σ 참고값').getRange('F6:F9').formulas =
  [6,7,8,9].map(row => [`=C${row}/E${row}`]);
wb.recalculate();
const thresholds = wb.worksheets.getItem('3σ 참고값').getRange('F6:F9').values;
if (thresholds.some(([value], i) => !Number.isFinite(value) ||
    Math.abs(value - tables['3σ 참고값'][i + 1][4]) > 1e-9)) {
  throw new Error('Excel threshold formulas differ from Python calculations');
}
const file = await SpreadsheetFile.exportXlsx(wb);
await file.save(path.join(folder, 'P2_Results.xlsx'));
if (process.env.P2_PREVIEW) {
  const preview = await wb.render({ sheetName: '3σ 참고값', range: 'A1:H9', scale: 1, format: 'png' });
  await fs.writeFile(process.env.P2_PREVIEW, new Uint8Array(await preview.arrayBuffer()));
}
