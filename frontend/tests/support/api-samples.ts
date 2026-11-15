/**
 * Synthetic API responses generated from the backend's own OpenAPI document, so screen tests
 * exercise every field the API promises without copying any knowledge-base content into the
 * repository. Values are deterministic and obviously fake ("title-1", 0.5, 2025-03-01).
 */
import spec from "@/lib/api/openapi.json";

type Schema = {
  $ref?: string;
  type?: string | string[];
  enum?: unknown[];
  format?: string;
  properties?: Record<string, Schema>;
  additionalProperties?: boolean | Schema;
  items?: Schema;
  allOf?: Schema[];
  oneOf?: Schema[];
  anyOf?: Schema[];
  nullable?: boolean;
  minimum?: number;
  maximum?: number;
};

const components = (spec as unknown as { components: { schemas: Record<string, Schema> } }).components.schemas;
const paths = (spec as unknown as { paths: Record<string, Record<string, { responses?: Record<string, { content?: Record<string, { schema?: Schema }> }> }>> }).paths;

function resolve(schema: Schema): Schema {
  let current = schema;
  while (current.$ref) current = components[current.$ref.split("/").pop()!]!;
  return current;
}

export function sample(schema: Schema | undefined, name = "value", index = 0, depth = 0): unknown {
  if (!schema || depth > 8) return null;
  const s = resolve(schema);
  if (s.allOf?.length === 1) return sample(s.allOf[0], name, index, depth + 1);
  if (s.allOf) return Object.assign({}, ...s.allOf.map((part) => sample(part, name, index, depth + 1) as object));
  const options = s.oneOf ?? s.anyOf;
  if (options) {
    const usable = options.filter((o) => resolve(o).type !== "null");
    return sample(usable[index % usable.length] ?? options[0], name, index, depth + 1);
  }
  if (s.enum) return s.enum.filter((v) => v !== null)[index % s.enum.filter((v) => v !== null).length];
  const type = Array.isArray(s.type) ? s.type.find((t) => t !== "null") : s.type;
  switch (type) {
    case "object":
    case undefined: {
      if (!s.properties) return {};
      return Object.fromEntries(Object.entries(s.properties).map(([key, value]) => [key, sample(value, key, index, depth + 1)]));
    }
    case "array":
      return [0, 1].map((i) => sample(s.items, name, i, depth + 1));
    case "integer":
      return s.minimum !== undefined && s.minimum > 2 ? s.minimum : 2 + index;
    case "number":
      return s.maximum !== undefined && s.maximum <= 1 ? 0.5 + index * 0.1 : 0.5 + index;
    case "boolean":
      return index % 2 === 0;
    case "string":
      if (s.format === "date") return `2025-03-0${index + 1}`;
      if (s.format === "date-time") return `2025-03-0${index + 1}T10:00:00Z`;
      if (s.format === "uri") return `https://example.test/${name}`;
      return `${name}-${index + 1}`;
    default:
      return null;
  }
}

/** Find the OpenAPI operation for a concrete path such as /api/sage/facts/abc. */
export function sampleResponse(method: string, pathname: string): unknown {
  const concrete = pathname.replace(/^\/api\/sage\//, "/api/v1/").replace(/\/+$/, "");
  for (const [template, operations] of Object.entries(paths)) {
    const pattern = new RegExp(`^${template.replace(/\/+$/, "").replace(/\{[^}]+\}/g, "[^/]+")}/?$`);
    if (!pattern.test(concrete)) continue;
    const operation = operations[method.toLowerCase()];
    const ok = operation?.responses?.["200"] ?? operation?.responses?.["201"];
    const schema = ok?.content?.["application/json"]?.schema;
    if (ok?.content?.["text/markdown"] || ok?.content?.["text/plain"]) return "# Report\n\nSynthetic report.";
    return sample(schema);
  }
  throw new Error(`No OpenAPI operation for ${method} ${pathname}`);
}
