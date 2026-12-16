import { pathToFileURL } from "node:url"
import readline from "node:readline"

const {default:plugin} = await import(pathToFileURL(process.argv[2]))
const server = await plugin.server({})
let emit
let release
const stop = await plugin.setup({event:{ subscribe: () => (async function* () {
  while (true) {
    const next = await new Promise(resolve => {emit=resolve})
    if (!next) return
    yield next
    release()
  }
})() }})
console.log("ready")
for await (const line of readline.createInterface({input:process.stdin})) {
  const event=JSON.parse(line)
  if (event.data) await new Promise(resolve => {release=resolve;emit(event)})
  else await server.event({event})
  console.log("ok")
}
emit(null)
stop()
await server.event({event:{type:"server.instance.disposed"}})
