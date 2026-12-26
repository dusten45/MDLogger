import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { parseDeck, serializeDeck } from "../../decks/deckSelection";
import { matchesDeckSearch } from "../../i18n/deckTranslations";
import { useI18n } from "../../i18n/useI18n";
import "./record.css";

interface Props {
    id: string;
    label: string;
    value: string;
    decks: string[];
    onChange(value: string): void;
}

export function DeckField({ id, label, value, decks, onChange }: Props) {
    const { formatDeck, t } = useI18n();
    const input = useRef<HTMLInputElement>(null);
    const [snapshot, setSnapshot] = useState<string | null>(null);
    const [query, setQuery] = useState("");
    const [active, setActive] = useState(-1);
    const open = snapshot !== null;
    const themes = useMemo(() => new Set(decks), [decks]);
    const selected = parseDeck(value, themes);
    const options = decks.filter(key => !selected.includes(key) && matchesDeckSearch(key, query));
    const listId = id + "-options";
    const activeId = open && options[active] ? listId + "-" + active : undefined;

    useEffect(() => {
        if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
    }, [activeId]);

    function begin() {
        if (!open) setSnapshot(value);
    }

    function close() {
        setSnapshot(null);
        setQuery("");
        setActive(-1);
    }

    function add(key: string, keepOpen: boolean) {
        onChange(serializeDeck([...selected, key]));
        input.current?.focus();
        if (!keepOpen) close();
        else {
            setQuery("");
            setActive(-1);
        }
    }

    function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
        if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            begin();
            const down = event.key === "ArrowDown";
            setActive(active < 0 ? (down ? 0 : options.length - 1)
                : Math.max(0, Math.min(options.length - 1, active + (down ? 1 : -1))));
        } else if (open && event.key === "Enter") {
            event.preventDefault();
            if (options[active]) add(options[active], event.shiftKey);
        } else if (snapshot !== null && event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            onChange(snapshot);
            close();
        }
    }

    return <div className="field">
        <label className="field__label" htmlFor={id}>{label}</label>
        <div className="deck-combo" onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) close();
        }}>
            <div className="deck-combo__tags">
                {selected.map(key => <button type="button" key={key} className="deck-combo__tag"
                    onMouseDown={event => event.preventDefault()}
                    aria-label={t("{deck} 제거", { deck: formatDeck(key, themes) })}
                    onClick={() => {
                        onChange(serializeDeck(selected.filter(item => item !== key)));
                        setActive(-1);
                        input.current?.focus();
                    }}>{formatDeck(key, themes)} ×</button>)}
                <input ref={input} className="deck-combo__input" id={id} type="text"
                    role="combobox" aria-autocomplete="list" aria-haspopup="grid"
                    aria-expanded={open} aria-controls={listId} aria-activedescendant={activeId}
                    aria-keyshortcuts="Shift+Enter" autoComplete="off" spellCheck={false}
                    placeholder={t("덱 이름 또는 별칭")} value={query}
                    onClick={begin} onChange={event => {
                        begin();
                        setQuery(event.target.value);
                        setActive(-1);
                    }} onKeyDown={handleKeyDown} />
            </div>
            <div className="deck-combo__popup" hidden={!open}>
                <div id={listId} role="grid" aria-label={label} onMouseDown={event => event.preventDefault()}>
                    {open && options.map((key, index) => (
                        <div className="deck-combo__row" key={key} role="row">
                            <div role="gridcell" id={listId + "-" + index} aria-selected={index === active}>
                                <button type="button" tabIndex={-1} className="deck-combo__option"
                                    data-active={index === active} onClick={() => add(key, false)}>
                                    {formatDeck(key, themes)}
                                </button>
                            </div>
                            <div role="gridcell">
                                <button type="button" tabIndex={-1}
                                    aria-label={t("{deck} 추가 후 계속 선택", { deck: formatDeck(key, themes) })}
                                    onClick={() => add(key, true)}>＋</button>
                            </div>
                        </div>
                    ))}
                </div>
                {!options.length && <p className="deck-combo__empty field-hint" role="status">
                    {t("일치하는 덱이 없습니다.")}
                </p>}
            </div>
        </div>
    </div>;
}
