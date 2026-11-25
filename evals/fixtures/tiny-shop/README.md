# Tiny Shop

A small order service. Customers sign in, place orders made of line items, and see their order history
with totals. It is a Python HTTP API with a TypeScript web client.

## Run

```bash
pip install -r requirements.txt
TINY_SHOP_SECRET=change-me uvicorn app.main:app --port 8080
```
