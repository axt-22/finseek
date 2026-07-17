import { useEffect, useRef, useState } from "react";
import { autocomplete } from "../api.js";

const DEBOUNCE_MS = 150;

export default function SearchBar({ initialValue = "", onSearch, disabled }) {
  const [value, setValue] = useState(initialValue);
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [highlighted, setHighlighted] = useState(-1);
  const debounceRef = useRef(null);
  const containerRef = useRef(null);

  useEffect(() => {
    function handleClickOutside(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function handleChange(e) {
    const next = e.target.value;
    setValue(next);
    setHighlighted(-1);

    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (!next.trim()) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    debounceRef.current = setTimeout(async () => {
      const data = await autocomplete(next, 6);
      setSuggestions(data.suggestions || []);
      setOpen((data.suggestions || []).length > 0);
    }, DEBOUNCE_MS);
  }

  function fire(text) {
    const trimmed = text.trim();
    if (!trimmed) return;
    setValue(trimmed);
    setOpen(false);
    setSuggestions([]);
    onSearch(trimmed);
  }

  function handleSubmit(e) {
    e.preventDefault();
    fire(highlighted >= 0 ? suggestions[highlighted] : value);
  }

  function handleKeyDown(e) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlighted((h) => (h + 1) % suggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlighted((h) => (h <= 0 ? suggestions.length - 1 : h - 1));
    } else if (e.key === "Escape") {
      setOpen(false);
      setHighlighted(-1);
    }
  }

  return (
    <div className="search-bar-wrap" ref={containerRef}>
      <form className="search-bar" onSubmit={handleSubmit} role="search" autoComplete="off">
        <span className="search-bar__glyph" aria-hidden="true">
          ▸
        </span>
        <input
          className="search-bar__input"
          type="text"
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          placeholder="Search financial news…"
          maxLength={200}
          aria-label="Search financial news"
          aria-expanded={open}
          aria-autocomplete="list"
          autoFocus
        />
        <button className="search-bar__submit" type="submit" disabled={disabled || !value.trim()}>
          Search
        </button>
      </form>

      {open && suggestions.length > 0 && (
        <ul className="suggestions" role="listbox">
          {suggestions.map((s, i) => (
            <li
              key={s}
              role="option"
              aria-selected={i === highlighted}
              className={`suggestions__item${i === highlighted ? " suggestions__item--active" : ""}`}
              onMouseDown={(e) => {
                e.preventDefault(); // keep focus so the click still registers before blur closes the list
                fire(s);
              }}
              onMouseEnter={() => setHighlighted(i)}
            >
              <span className="suggestions__glyph" aria-hidden="true">
                ⌕
              </span>
              {s}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
