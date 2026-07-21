# PKWT API Contract

- `GET|POST /api/employment-contracts`
- `GET|PATCH /api/employment-contracts/{id}`
- `POST /api/employment-contracts/{id}/activate|renew|stop|terminate`
- `GET /api/employment-contracts/expiring`
- `GET /api/employees/{id}/employment-contracts`
- `GET /api/employees/{id}/employment-contracts/next-sequence`
- `POST /api/employment-contracts/{id}/generate-document`
- `GET /api/employment-contracts/{id}/document`
- `POST /api/employment-contracts/import/preview`

Error memakai code domain terstruktur dan activation mengembalikan daftar `missing`.
