import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=name=>readFileSync(new URL('../static/'+name,import.meta.url),'utf8');
const css=read('style.css'),guide=read('guide.html'),html=read('index.html');
for(const [file,source] of [['main CSS',css],['guide',guide],['polish',read('polish.css')],['Echo / Space',read('v2.css')],['Agents',read('agent_team.css')]]){
 assert.doesNotMatch(source,/Cinzel|Trajan Pro|Iowan Old Style|Alegreya Sans/i,file+' should not select decorative typefaces');
}
assert.match(css,/--font:\s*ui-sans-serif/);
assert.match(css,/\.settings header h2[^}]*font-family:\s*var\(--font\)/);
assert.match(css,/\.brain-view\[data-style="constellation"\][^}]*font-family:\s*var\(--font\)/);
assert.match(css,/#canvasText[^}]*font:\s*16px\/1\.7 var\(--font\)/);
assert.match(guide,/--display:\s*var\(--body\)/);
assert.match(html,/style\.css\?v=themes3-normalfont/);
assert.match(html,/guide\.html\?v=guide5-normalfont/);
assert.match(css,/\.md :not\(pre\) > code[^}]*font-family:\s*var\(--mono\)/);
console.log('All Athena UI heading styles use the standard sans-serif family; code retains monospace.');
