import client from "./client";

/** GET /analyst/queue → AnalystTicketView[] (UNDER_EVALUATION + AWAITING_USER, user replies first) */
export async function getQueue() {
  const { data } = await client.get("/analyst/queue");
  return data;
}

/**
 * POST /analyst/{id}/approve
 * payload: {final_reply, analyst_feedback, category?, subcategory?, save_as_kb, kb_title?}
 */
export async function approveTicket(id, payload) {
  const { data } = await client.post(`/analyst/${id}/approve`, payload);
  return data;
}

/** POST /analyst/{id}/ask {question} → AnalystTicketView (AWAITING_USER). One question per ticket. */
export async function askUser(id, question) {
  const { data } = await client.post(`/analyst/${id}/ask`, { question });
  return data;
}

/** POST /analyst/{id}/regenerate {category?, subcategory?} → AnalystTicketView with a new draft */
export async function regenerateDraft(id, payload) {
  const { data } = await client.post(`/analyst/${id}/regenerate`, payload);
  return data;
}
