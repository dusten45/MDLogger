import { useState, type ReactNode } from "react";
import { useAuth } from "../auth/useAuth";
import { HistoryEditorContext, QueryContext, RecordContext } from "./recordContext";
import { SessionQueries } from "./sessionQueries";
import { useRecordController } from "./useRecordController";
import { useHistoryEditor } from "./useHistoryEditor";

// 화면 이동과 무관하게 요청을 유지하되, 인증 범위를 벗어나면 함께 폐기한다.
export function RecordProvider({ children }: { children: ReactNode }) {
    const { session, sessionGeneration } = useAuth();
    return <RecordScope key={`${session?.user.id}:${sessionGeneration}`}>{children}</RecordScope>;
}

function RecordScope({ children }: { children: ReactNode }) {
    const { isSessionCurrent } = useAuth();
    const [queries] = useState(() => new SessionQueries(isSessionCurrent));
    const record = useRecordController(queries);
    const editor = useHistoryEditor(queries);
    return <QueryContext.Provider value={queries}>
        <HistoryEditorContext.Provider value={editor}>
            <RecordContext.Provider value={record}>{children}</RecordContext.Provider>
        </HistoryEditorContext.Provider>
    </QueryContext.Provider>;
}
