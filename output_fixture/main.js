const fs = require('node:fs')
fs.appendFileSync(process.env.GITHUB_OUTPUT, 'visible=declared\nextra=additional\n')

