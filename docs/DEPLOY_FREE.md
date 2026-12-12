# Free online demo: Vercel (front end) + Render (backend) + Neon (database)

Cost: Rs 0 hosting. Sarvam AI usage is paid per use after its free credits.
Limits: the free backend sleeps after 15 idle minutes (about 1 minute to wake) and has no disk, so recordings and photos
are lost on restart. Complaints, users and themes live in Neon and stay. Demo data only; do not enter real citizen data.

## 1. Neon (database)
1. https://console.neon.tech , sign in with GitHub, create a project (region: Singapore).
2. Click Connect. Turn OFF "Connection pooling". Copy the connection string (starts with postgresql://). Keep it secret.

## 2. Render (backend)
1. https://dashboard.render.com , sign in with GitHub, New, Blueprint, pick the gramsetu repo, branch main.
2. Fill the three prompted values: DATABASE_URL (Neon string), BACKEND_CORS_ORIGINS (use https://placeholder.vercel.app for now),
   SARVAM_API_KEY (your Sarvam key). Apply. The first build takes several minutes.
3. Open https://<your-service>.onrender.com/api/v1/ready . It must show {"ready": true}.

## 3. Vercel (front end)
1. https://vercel.com/new , import the gramsetu repo.
2. Root Directory: apps/web . Framework: Next.js (auto).
3. Environment variable: NEXT_PUBLIC_API_URL = https://<your-service>.onrender.com/api/v1  (no trailing slash). Deploy.

## 4. Connect them
Render, your service, Environment: set BACKEND_CORS_ORIGINS to your Vercel address (https://<project>.vercel.app, no trailing slash).
Save; Render redeploys.

## 5. Test
Open the Vercel address. Citizen: tap the mic and speak a complaint. Officials: /official/login, admin / Password@123.
Open the backend /api/v1/ready link a minute before any demo to wake it.
