import {build} from "esbuild";
import {dirname} from "node:path";
import {readFile, writeFile} from "node:fs/promises";

const result = await build({
  entryPoints: ["websrc/notebook.js"],
  bundle: true,
  format: "iife",
  minify: true,
  legalComments: "none",
  metafile: true,
  outfile: "seneca_desktop/web/notebook/notebook.js",
  loader: {".woff2": "dataurl"},
  plugins: [{
    name: "katex-woff2",
    setup(build) {
      build.onLoad({filter: /katex[.]css$/}, async ({path}) => ({
        contents: (await readFile(path, "utf8")).replace(/,\s*url\([^)]*\.(?:woff|ttf)\)\s*format\([^)]*\)/g, ""),
        loader: "css",
        resolveDir: dirname(path)
      }));
    }
  }]
});
const packages = new Set();
for (const file of Object.keys(result.metafile.inputs)) {
  const match = file.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)/);
  if (match) packages.add(match[1]);
}
const licenses = [];
for (const name of [...packages].sort()) {
  const source = `node_modules/${name}/`;
  const {version} = JSON.parse(await readFile(source + "package.json", "utf8"));
  let license;
  for (const filename of ["LICENSE", "LICENSE.md", "LICENSE.txt", "LICENSE-MIT", "license"]) {
    try {
      license = await readFile(source + filename, "utf8");
      break;
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  if (!license) throw new Error(`Missing license for ${name}`);
  licenses.push(`${name} ${version}\n${license.trim()}`);
}
await writeFile("THIRD_PARTY_LICENSES/Notebook-Web-LICENSES.txt", licenses.join("\n\n"));
