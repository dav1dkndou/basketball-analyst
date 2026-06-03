module.exports = {
  apps: [
    {
      name: 'basketball-api',
      cwd: '/var/www/basketball-analyst/backend',
      script: 'venv/bin/gunicorn',
      args: '--bind 127.0.0.1:5050 --workers 2 --timeout 1800 --graceful-timeout 1800 app:app',
      interpreter: 'none',
      env: {
        FLASK_ENV: 'production',
      },
      autorestart: true,
      watch: false,
      max_memory_restart: '1G',
    },
    {
      name: 'basketball-frontend',
      cwd: '/var/www/basketball-analyst/frontend',
      script: 'npx',
      args: 'serve dist -l 5051',
      interpreter: 'none',
      env: {
        PM2_SERVE_SPA: 'true',
      },
      autorestart: true,
      watch: false,
      max_memory_restart: '200M',
    },
  ],
};
