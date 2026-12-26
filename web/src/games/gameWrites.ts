import { classifyOperationError, type OperationError } from "../i18n/errors";
import {
    createGame, deleteGame, updateGame, GameConflictError, GameMutationRejectedError,
    type CreateAttempt,
} from "./gameApi";
import type { Game, GamePayload } from "./types";

export type HistoryChange =
    | { kind: "update"; game: Game; payload: GamePayload }
    | { kind: "delete"; game: Game };

type GameWrite = HistoryChange | { kind: "create"; attempt: CreateAttempt };

export type WriteResult =
    | { status: "saved" }
    | { status: "conflict"; failure: OperationError; remote: Game | null }
    | { status: "rejected" | "unconfirmed"; failure: OperationError };

// Only a receipt confirms a write. Subsequent reads cannot revoke it.
export async function writeGame(change: GameWrite, invalidate: () => void): Promise<WriteResult> {
    try {
        switch (change.kind) {
            case "create":
                await createGame(change.attempt);
                break;
            case "update":
                await updateGame(change.game.id, change.game.change_version, change.payload);
                break;
            case "delete":
                await deleteGame(change.game.id, change.game.change_version);
                break;
        }
        return { status: "saved" };
    } catch (error) {
        const operation = change.kind === "update" ? "updateGame"
            : change.kind === "delete" ? "deleteGame"
            : error instanceof GameMutationRejectedError || error instanceof GameConflictError
                ? "createGame" : "confirmGameSave";
        const failure = classifyOperationError(operation, error);
        if (error instanceof GameConflictError) {
            return { status: "conflict", failure, remote: error.result.remote ?? null };
        }
        return { status: error instanceof GameMutationRejectedError ? "rejected" : "unconfirmed", failure };
    } finally {
        invalidate();
    }
}
