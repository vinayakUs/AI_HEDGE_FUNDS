# Nginx Setup

## Local development

1. Add `127.0.0.1 fundanalysis.local` to `/etc/hosts`
2. Copy `deploy/nginx/fundanalysis.local.conf` into your Nginx sites folder
3. Enable the site
4. Start Flask on `127.0.0.1:5000`
5. Start Angular on `127.0.0.1:4200`
6. Open `http://fundanalysis.local`

Example commands on Ubuntu:

```bash
sudo cp deploy/nginx/fundanalysis.local.conf /etc/nginx/sites-available/fundanalysis.local
sudo ln -s /etc/nginx/sites-available/fundanalysis.local /etc/nginx/sites-enabled/fundanalysis.local
sudo nginx -t
sudo systemctl reload nginx
```

## Production

1. Build Angular
2. Copy the Angular browser build into `/var/www/fundanalysis/frontend/browser`
3. Run Flask behind `127.0.0.1:5000`
4. Install TLS certificates for `fundanalysis.com`
5. Copy `deploy/nginx/fundanalysis.com.conf` into your Nginx sites folder
6. Reload Nginx

Example build flow:

```bash
cd frontend
npm run build
```

The production config expects the Angular output at:

`/var/www/fundanalysis/frontend/browser`
