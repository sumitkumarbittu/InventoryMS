import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'

const source = resolve(import.meta.dirname, '../../engineering/evidence/phase-03/openapi.json')
const target = resolve(import.meta.dirname, '../src/api/generated.ts')
const document = JSON.parse(readFileSync(source, 'utf8'))

function typeFor(schema) {
  if (schema.$ref) return schema.$ref.split('/').at(-1)
  if (Object.hasOwn(schema, 'const')) return JSON.stringify(schema.const)
  if (schema.anyOf) return schema.anyOf.map(typeFor).join(' | ')
  if (schema.enum) return schema.enum.map(value => JSON.stringify(value)).join(' | ')
  if (schema.type === 'array') return `Array<${typeFor(schema.items ?? {})}>`
  if (schema.type === 'string') return 'string'
  if (schema.type === 'integer' || schema.type === 'number') return 'number'
  if (schema.type === 'boolean') return 'boolean'
  if (schema.type === 'null') return 'null'
  if (schema.type === 'object' && schema.additionalProperties) {
    return `Record<string, ${schema.additionalProperties === true ? 'unknown' : typeFor(schema.additionalProperties)}>`
  }
  return 'unknown'
}

const lines = [
  '// Generated from engineering/evidence/phase-03/openapi.json. Do not edit by hand.',
  '',
]
for (const [name, schema] of Object.entries(document.components.schemas)) {
  if (schema.type !== 'object') continue
  lines.push(`export interface ${name} {`)
  const required = new Set(schema.required ?? [])
  for (const [field, shape] of Object.entries(schema.properties ?? {})) {
    lines.push(`  ${JSON.stringify(field)}${required.has(field) ? '' : '?'}: ${typeFor(shape)}`)
  }
  if (schema.additionalProperties === true) lines.push('  [key: string]: unknown')
  lines.push('}', '')
}
const paths = Object.keys(document.paths).sort()
lines.push(`export type ApiPath = ${paths.map(path => JSON.stringify(path)).join(' |\n  ')}`)
lines.push('')
const output = lines.join('\n')
if (process.argv.includes('--check')) {
  if (readFileSync(target, 'utf8') !== output) {
    process.stderr.write('Generated API types are stale. Run npm run generate:api.\n')
    process.exit(1)
  }
} else {
  mkdirSync(dirname(target), { recursive: true })
  writeFileSync(target, output)
}
