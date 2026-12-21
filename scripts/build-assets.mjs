import { transform } from 'esbuild';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

const source = path.resolve('static');
const output = path.resolve('.asset_build');
let files = 0;

async function visit(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const input = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      await visit(input);
      continue;
    }
    const extension = path.extname(entry.name);
    if (extension !== '.js' && extension !== '.css') continue;
    const relative = path.relative(source, input);
    const destination = path.join(output, relative);
    const content = await readFile(input, 'utf8');
    const result = await transform(content, {
      loader: extension === '.js' ? 'js' : 'css',
      minify: true,
      legalComments: 'eof',
      sourcemap: false,
      target: 'es2020',
      sourcefile: relative.replaceAll('\\', '/'),
    });
    await mkdir(path.dirname(destination), { recursive: true });
    await writeFile(destination, result.code);
    files += 1;
  }
}

await visit(source);
process.stdout.write(`Built ${files} production CSS/JS assets without source maps.\n`);
