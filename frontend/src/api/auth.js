import client from "./client";

/** POST /auth/login as an OAuth2 form → {access_token, token_type, user} */
export async function login(username, password) {
  const form = new URLSearchParams({ username, password });
  const { data } = await client.post("/auth/login", form);
  return data;
}

/** GET /auth/me → {id, username, full_name, role} */
export async function getMe() {
  const { data } = await client.get("/auth/me");
  return data;
}
