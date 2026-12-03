import json
from datetime import date, datetime
from pathlib import Path

import streamlit as st


DATA_FILE = Path(__file__).with_name("todos.json")
Todo = dict[str, object]


def _is_iso_datetime(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def _validate_todo(todo: object, index: int) -> Todo:
    if not isinstance(todo, dict):
        raise ValueError(f"{index}번째 작업이 객체가 아닙니다.")

    required = {"id", "text", "created_at", "priority", "done"}
    if not required.issubset(todo):
        raise ValueError(f"{index}번째 작업에 필수 항목이 없습니다.")

    todo_id = todo["id"]
    text = todo["text"]
    priority = todo["priority"]
    done = todo["done"]
    due = todo.get("due")
    done_at = todo.get("done_at")

    if not isinstance(todo_id, int) or isinstance(todo_id, bool) or todo_id < 1:
        raise ValueError(f"{index}번째 작업의 id가 올바르지 않습니다.")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{index}번째 작업의 내용이 비어 있습니다.")
    if not _is_iso_datetime(todo["created_at"]):
        raise ValueError(f"{index}번째 작업의 created_at이 올바르지 않습니다.")
    if (
        not isinstance(priority, int)
        or isinstance(priority, bool)
        or not 1 <= priority <= 5
    ):
        raise ValueError(f"{index}번째 작업의 priority는 1~5여야 합니다.")
    if not isinstance(done, bool):
        raise ValueError(f"{index}번째 작업의 done이 올바른 boolean이 아닙니다.")
    if due is not None:
        if not isinstance(due, str):
            raise ValueError(f"{index}번째 작업의 due가 올바르지 않습니다.")
        try:
            date.fromisoformat(due)
        except ValueError as error:
            raise ValueError(f"{index}번째 작업의 due가 올바르지 않습니다.") from error
    if done:
        if not _is_iso_datetime(done_at):
            raise ValueError(f"{index}번째 완료 작업에 done_at이 없습니다.")
    elif done_at is not None:
        raise ValueError(f"{index}번째 미완료 작업에 done_at이 설정되어 있습니다.")

    return todo


def load_todos(path: Path | None = None) -> list[Todo]:
    path = DATA_FILE if path is None else path
    if not path.exists():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} 파일의 JSON 형식이 올바르지 않습니다.") from error

    if not isinstance(data, list):
        raise ValueError(f"{path} 파일의 최상위 값은 작업 목록이어야 합니다.")

    todos = [_validate_todo(item, index) for index, item in enumerate(data, 1)]
    ids = [todo["id"] for todo in todos]
    if len(ids) != len(set(ids)):
        raise ValueError("todos.json에 중복된 id가 있습니다.")
    return todos


def save_todos(todos: list[Todo], path: Path | None = None) -> None:
    path = DATA_FILE if path is None else path
    temporary_path = path.with_name(path.name + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps(todos, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(path)
    except OSError:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
        raise


def add_todo(
    todos: list[Todo],
    text: str,
    due: str | None = None,
    priority: int = 3,
) -> Todo:
    text = text.strip()
    if not text:
        raise ValueError("작업 내용은 비워 둘 수 없습니다.")
    if not 1 <= priority <= 5:
        raise ValueError("우선순위는 1~5 사이여야 합니다.")
    if due is not None:
        try:
            date.fromisoformat(due)
        except ValueError as error:
            raise ValueError("마감일은 YYYY-MM-DD 형식이어야 합니다.") from error

    todo: Todo = {
        "id": max((int(item["id"]) for item in todos), default=0) + 1,
        "text": text,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "priority": priority,
        "done": False,
    }
    if due is not None:
        todo["due"] = due
    todos.append(todo)
    return todo


def complete_todo(todos: list[Todo], todo_id: int) -> bool:
    for todo in todos:
        if todo["id"] == todo_id:
            if todo["done"]:
                return False
            todo["done"] = True
            todo["done_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
            return True
    raise ValueError(f"id {todo_id}인 작업을 찾을 수 없습니다.")


def delete_todo(todos: list[Todo], todo_id: int) -> None:
    for index, todo in enumerate(todos):
        if todo["id"] == todo_id:
            del todos[index]
            return
    raise ValueError(f"id {todo_id}인 작업을 찾을 수 없습니다.")


def clear_done(todos: list[Todo]) -> int:
    remaining = [todo for todo in todos if not todo["done"]]
    removed = len(todos) - len(remaining)
    todos[:] = remaining
    return removed


def _save_and_rerun(candidate: list[Todo], message: str) -> None:
    try:
        save_todos(candidate)
    except OSError as error:
        st.error(f"작업을 저장할 수 없습니다: {error}")
        return
    st.session_state["todo_flash"] = message
    st.rerun()


def main() -> None:
    st.set_page_config(page_title="To-do", page_icon="✅", layout="wide")
    st.title("✅ To-do")
    st.caption("작업을 기록하고 진행 상황을 관리하세요.")

    try:
        todos = load_todos()
    except (OSError, ValueError) as error:
        st.error(f"작업 파일을 읽을 수 없습니다: {error}")
        st.stop()

    flash_message = st.session_state.pop("todo_flash", None)
    if flash_message:
        st.success(flash_message)

    with st.sidebar:
        st.header("작업 추가")
        with st.form("add_todo_form", clear_on_submit=True):
            text = st.text_input("작업 내용")
            due_date = st.date_input("마감일 (선택)", value=None)
            priority = st.select_slider(
                "우선순위",
                options=[1, 2, 3, 4, 5],
                value=3,
                format_func=lambda value: f"{value} (기본)" if value == 3 else str(value),
            )
            submitted = st.form_submit_button(
                "추가",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            if not text.strip():
                st.error("작업 내용을 입력해 주세요.")
            else:
                candidate = [dict(todo) for todo in todos]
                try:
                    todo = add_todo(
                        candidate,
                        text,
                        due_date.isoformat() if due_date is not None else None,
                        priority,
                    )
                except ValueError as error:
                    st.error(str(error))
                else:
                    _save_and_rerun(candidate, f'작업을 추가했습니다. (ID: {todo["id"]})')

    done_count = sum(bool(todo["done"]) for todo in todos)
    active_count = len(todos) - done_count
    metric_columns = st.columns(3)
    metric_columns[0].metric("전체 작업", len(todos))
    metric_columns[1].metric("진행 중", active_count)
    metric_columns[2].metric("완료", done_count)

    heading, clear_column = st.columns([5, 1.5])
    heading.subheader("작업 목록")
    if clear_column.button("완료 작업 정리", disabled=done_count == 0):
        candidate = [dict(todo) for todo in todos]
        removed = clear_done(candidate)
        if removed:
            _save_and_rerun(candidate, f"완료 작업 {removed}개를 정리했습니다.")

    selected_status = st.radio(
        "작업 필터",
        ["전체", "진행 중", "완료"],
        horizontal=True,
        label_visibility="collapsed",
    )
    visible_todos = [
        todo
        for todo in todos
        if selected_status == "전체"
        or (selected_status == "완료" and todo["done"])
        or (selected_status == "진행 중" and not todo["done"])
    ]

    if not visible_todos:
        st.info("표시할 작업이 없습니다.")
        return

    for todo in visible_todos:
        with st.container(border=True):
            task_column, priority_column, complete_column, delete_column = st.columns(
                [5, 1.2, 1, 1]
            )
            task_column.text(str(todo["text"]))
            due = str(todo.get("due") or "마감일 없음")
            created = str(todo["created_at"])
            details = f'ID {todo["id"]} · 우선순위 {todo["priority"]} · {due} · 생성 {created}'
            if todo["done"]:
                details += f' · 완료 {todo["done_at"]}'
            task_column.caption(details)
            priority_column.markdown(f'**P{todo["priority"]}**')

            is_done = bool(todo["done"])
            if complete_column.button(
                "완료됨" if is_done else "완료",
                key=f'complete_{todo["id"]}',
                disabled=is_done,
                use_container_width=True,
            ):
                candidate = [dict(item) for item in todos]
                complete_todo(candidate, int(todo["id"]))
                _save_and_rerun(candidate, f'ID {todo["id"]} 작업을 완료했습니다.')

            if delete_column.button(
                "삭제",
                key=f'delete_{todo["id"]}',
                use_container_width=True,
            ):
                candidate = [dict(item) for item in todos]
                delete_todo(candidate, int(todo["id"]))
                _save_and_rerun(candidate, f'ID {todo["id"]} 작업을 삭제했습니다.')


if __name__ == "__main__":
    main()
