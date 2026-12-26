import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import type { OperationError } from "../i18n/errors";
import { useSettings } from "../settings/useSettings";
import { changedEditFields, gameToFormState, type GameFormState } from "./formModel";
import { writeGame, type HistoryChange } from "./gameWrites";
import type { SessionQueries } from "./sessionQueries";
import type { Game, GameMode } from "./types";

interface Edit {
    game: Game;
    initial: GameFormState;
    changes: Partial<GameFormState>;
    conflict?: { remote: Game | null };
}

// Owned by the login scope so route changes cannot orphan a draft or a pending save.
export function useHistoryEditor(queries: SessionQueries) {
    const { isSessionCurrent } = useAuth();
    const { settings } = useSettings();
    const [edit, setEdit] = useState<Edit | null>(null);
    const [saving, setSaving] = useState(false);
    const [failure, setFailure] = useState<OperationError | null>(null);
    const pending = useRef(false);
    const dirty = !!edit && Object.keys(edit.changes).length > 0;
    useEffect(() => {
        if (!dirty && !saving) return;
        const handler = (event: BeforeUnloadEvent) => event.preventDefault();
        window.addEventListener("beforeunload", handler);
        return () => window.removeEventListener("beforeunload", handler);
    }, [dirty, saving]);

    function start(game: Game, mode: GameMode, keepChanges = false) {
        if (pending.current) return;
        const initial = gameToFormState(game, mode, settings);
        const changes = keepChanges && edit?.game.id === game.id ? changedEditFields(initial, edit.changes) : {};
        setEdit({ game, initial, changes });
        setFailure(null);
    }

    function patch(fields: Partial<GameFormState>) {
        if (pending.current) return;
        setEdit(current => current && {
            ...current, changes: changedEditFields(current.initial, { ...current.changes, ...fields }),
        });
        setFailure(null);
    }

    function cancel() {
        if (pending.current) return;
        setEdit(null);
        setFailure(null);
    }

    async function submit(change: HistoryChange) {
        if (pending.current || !isSessionCurrent()) return;
        pending.current = true;
        setSaving(true);
        setFailure(null);
        try {
            const result = await writeGame(change, queries.invalidate);
            if (!isSessionCurrent()) return;
            if (change.kind === "update") {
                if (result.status === "saved") setEdit(null);
                else if (result.status === "conflict") {
                    setEdit(current => current && { ...current, conflict: { remote: result.remote } });
                } else setFailure(result.failure);
            }
            return result;
        } finally {
            pending.current = false;
            if (isSessionCurrent()) setSaving(false);
        }
    }

    return {
        game: edit?.game, form: edit && { ...edit.initial, ...edit.changes }, conflict: edit?.conflict,
        dirty, saving, failure, start, patch, cancel, submit,
    };
}
