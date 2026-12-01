export async function listChats() {
  const response = await fetch("/api/chats", { credentials: "include" });
  if (!response.ok) {
    throw new Error("Could not load chats from MongoDB.");
  }
  return response.json();
}

export async function createChat(title = "New conversation") {
  const response = await fetch("/api/chats", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title })
  });
  if (!response.ok) {
    throw new Error("Could not create the chat.");
  }
  return response.json();
}

export async function updateChat(chatId, changes) {
  const response = await fetch(`/api/chats/${chatId}`, {
    method: "PUT",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes)
  });
  if (!response.ok) {
    throw new Error("Could not save the chat.");
  }
  return response.json();
}

export async function deleteChat(chatId) {
  const response = await fetch(`/api/chats/${chatId}`, {
    method: "DELETE",
    credentials: "include"
  });
  if (!response.ok) {
    throw new Error("Could not delete the chat.");
  }
  return response.json();
}
