const { exec } = require('child_process');

const INTERVAL = 1 * 60 * 60 * 1000;

function runScript() {
  const stamp = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Vancouver',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  }).format(new Date());
  console.log(`Running npm run scrape at ${stamp} (Vancouver) ...`);
  
  exec('npm run scrape', (err, stdout, stderr) => {
    if (err) console.error('Error:', err);
    if (stdout) console.log('Output:', stdout);
  });
}

// Run immediately, then every 1 hours
runScript();
setInterval(runScript, INTERVAL);
