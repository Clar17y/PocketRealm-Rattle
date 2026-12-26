# Turn routes

GET /api/v1/turns returns the projected bank without saving regeneration.
POST /api/v1/admin/turns/grant credits the signed-in administrator between 1 and 1,000,000 turns.
Credit stops at the cap. Both the answer and the admin_action log retain the amount requested.
The bank and activity log share a single receipt. A failed audit undoes the credit.
