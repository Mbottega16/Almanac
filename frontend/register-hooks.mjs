import * as nodeModule from "node:module";
import fs from "node:fs";

function pathHasExtension(p) {
  const lastSlash = p.lastIndexOf("/");
  const file = lastSlash >= 0 ? p.slice(lastSlash + 1) : p;
  return file.includes(".");
}

if (typeof nodeModule.registerHooks === "function") {
  nodeModule.registerHooks({
    resolve(specifier, context, nextResolve) {
      if (
        (specifier.startsWith("./") || specifier.startsWith("../")) &&
        !pathHasExtension(specifier)
      ) {
        for (const ext of [".ts", ".tsx", ".js", "/index.ts"]) {
          try {
            const testUrl = new URL(specifier + ext, context.parentURL);
            if (fs.existsSync(testUrl)) {
              return nextResolve(specifier + ext, context);
            }
          } catch {
            // ignore
          }
        }
      }
      return nextResolve(specifier, context);
    },
    load(url, context, nextLoad) {
      if (url.endsWith(".tsx")) {
        return nextLoad(url, { ...context, format: "module-typescript" });
      }
      if (url.endsWith(".json")) {
        return nextLoad(url, { ...context, importAttributes: { type: "json" } });
      }
      return nextLoad(url, context);
    },
  });
} else {
  const hooks = `
import fs from "node:fs";
export async function resolve(specifier, context, nextResolve) {
  const file = specifier.slice(specifier.lastIndexOf("/") + 1);
  if ((specifier.startsWith("./") || specifier.startsWith("../")) && !file.includes(".")) {
    for (const ext of [".ts", ".tsx", ".js", "/index.ts"]) {
      try {
        if (fs.existsSync(new URL(specifier + ext, context.parentURL))) {
          return nextResolve(specifier + ext, context);
        }
      } catch {}
    }
  }
  return nextResolve(specifier, context);
}
export async function load(url, context, nextLoad) {
  if (url.endsWith(".tsx")) return nextLoad(url.toString(), { ...context, format: "module-typescript" });
  if (url.endsWith(".json")) return nextLoad(url, { ...context, importAttributes: { type: "json" } });
  return nextLoad(url, context);
}
`;
  nodeModule.register("data:text/javascript," + encodeURIComponent(hooks));
}
