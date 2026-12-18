const state = {
  todos: [],
  filter: "all",
};

const form = document.querySelector("#todo-form");
const nameInput = document.querySelector("#todo-name");
const descriptionInput = document.querySelector("#todo-description");
const list = document.querySelector("#todos");
const empty = document.querySelector("#empty");
const counter = document.querySelector("#counter");
const chips = Array.from(document.querySelectorAll("[data-filter]"));

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

function visibleTodos() {
  if (state.filter === "open") {
    return state.todos.filter((todo) => !todo.complete);
  }
  if (state.filter === "done") {
    return state.todos.filter((todo) => todo.complete);
  }
  return state.todos;
}

function render() {
  const openCount = state.todos.filter((todo) => !todo.complete).length;
  counter.textContent = `${openCount} open`;

  chips.forEach((chip) => {
    chip.classList.toggle("active", chip.dataset.filter === state.filter);
  });

  const todos = visibleTodos();
  list.innerHTML = "";
  empty.classList.toggle("visible", todos.length === 0);

  todos.forEach((todo) => {
    const item = document.createElement("li");
    item.className = `todo${todo.complete ? " done" : ""}`;

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = todo.complete;
    checkbox.setAttribute("aria-label", `Toggle ${todo.name}`);
    checkbox.addEventListener("change", () => toggleTodo(todo.id, checkbox.checked));

    const content = document.createElement("div");
    content.className = "todo-content";

    const title = document.createElement("div");
    title.className = "todo-title";
    title.textContent = todo.name;

    const description = document.createElement("div");
    description.className = "todo-description";
    description.textContent = todo.description || "No notes";

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "delete";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", () => deleteTodo(todo.id));

    content.append(title, description);
    item.append(checkbox, content, deleteButton);
    list.append(item);
  });
}

async function loadTodos() {
  state.todos = await request("/api/todos");
  render();
}

async function addTodo(event) {
  event.preventDefault();
  const name = nameInput.value.trim();
  const description = descriptionInput.value.trim();
  if (!name) {
    nameInput.focus();
    return;
  }

  const todo = {
    name,
    description,
    id: crypto.randomUUID(),
    complete: false,
  };

  state.todos.push(todo);
  render();
  form.reset();
  nameInput.focus();

  try {
    await request("/api/todos", {
      method: "POST",
      body: JSON.stringify(todo),
    });
  } catch (error) {
    state.todos = state.todos.filter((current) => current.id !== todo.id);
    render();
    console.error("Unable to add todo", error);
  }
}

async function toggleTodo(id, complete) {
  const todo = state.todos.find((current) => current.id === id);
  if (!todo) {
    return;
  }

  const previousComplete = todo.complete;
  todo.complete = complete;
  render();

  try {
    await request(`/api/todos/${id}`, {
      method: "PUT",
      body: JSON.stringify({ complete }),
    });
  } catch (error) {
    const current = state.todos.find((candidate) => candidate.id === id);
    if (current && current.complete === complete) {
      current.complete = previousComplete;
      render();
    }
    console.error("Unable to update todo", error);
  }
}

async function deleteTodo(id) {
  const index = state.todos.findIndex((todo) => todo.id === id);
  if (index === -1) {
    return;
  }

  const [removed] = state.todos.splice(index, 1);
  render();

  try {
    await request(`/api/todos/${id}`, { method: "DELETE" });
  } catch (error) {
    if (!state.todos.some((todo) => todo.id === id)) {
      state.todos.splice(Math.min(index, state.todos.length), 0, removed);
      render();
    }
    console.error("Unable to delete todo", error);
  }
}

form.addEventListener("submit", addTodo);
chips.forEach((chip) => {
  chip.addEventListener("click", () => {
    state.filter = chip.dataset.filter;
    render();
  });
});

loadTodos().catch((error) => {
  empty.textContent = error.message || "Unable to load tasks.";
  empty.classList.add("visible");
});
