import { createContext, useContext } from "react";
import type { useRecordController } from "./useRecordController";
import type { useHistoryEditor } from "./useHistoryEditor";
import type { SessionQueries } from "./sessionQueries";

export const RecordContext = createContext<ReturnType<typeof useRecordController> | null>(null);
export const QueryContext = createContext<SessionQueries | null>(null);
export const HistoryEditorContext = createContext<ReturnType<typeof useHistoryEditor> | null>(null);

export function useSessionEditor() {
    const value = useContext(HistoryEditorContext);
    if (!value) throw new Error("Missing history editor");
    return value;
}

export function useSessionQueries() {
    const value = useContext(QueryContext);
    if (!value) throw new Error("Missing record scope");
    return value;
}

export function useRecord() {
    const value = useContext(RecordContext);
    if (!value) throw new Error("기록 상태는 로그인된 앱 안에서만 사용할 수 있습니다.");
    return value;
}
