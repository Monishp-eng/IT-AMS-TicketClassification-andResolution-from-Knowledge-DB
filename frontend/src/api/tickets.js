import client from "./client";

// Role "user" receives UserTicketView (no scores, evidence or drafts);
// analyst/admin receive the full TicketView. The backend decides from the token.

/** POST /tickets {description, app?, error_text?} → ticket */
export async function createTicket(payload) {
  const { data } = await client.post("/tickets", payload);
  return data;
}

/** GET /tickets → ticket[] (own tickets for role "user") */
export async function listTickets() {
  const { data } = await client.get("/tickets");
  return data;
}

/** GET /tickets/{id} → ticket */
export async function getTicket(id) {
  const { data } = await client.get(`/tickets/${id}`);
  return data;
}

/** POST /tickets/{id}/feedback {rating: "up" | "down"} */
export async function sendFeedback(id, rating) {
  const { data } = await client.post(`/tickets/${id}/feedback`, { rating });
  return data;
}

/** POST /tickets/{id}/reply {reply} → ticket (owner only, while AWAITING_USER) */
export async function replyToQuestion(id, reply) {
  const { data } = await client.post(`/tickets/${id}/reply`, { reply });
  return data;
}
