r"""Phase 8 FastAPI router for Advanced Ledger (CoA, Splits, Query, Reconciliation, Budgets, Receipts)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field

from backend.core.decks import DecksService
from backend.core.documents import DocumentsService
from backend.api._uploads import MAX_DEFAULT_UPLOAD_BYTES, MAX_MEDIA_UPLOAD_BYTES, read_upload_limited
from backend.core.ledger import LedgerService, UndoManager
from backend.core.ledger_advanced import LedgerAdvancedService
from backend.core.ledger_automation import LedgerAutomationService
from backend.core.ledger_excel import export_csv_bytes, export_excel_workbook_bytes
from backend.core.ledger_reports import LedgerReportsService


class AccountCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    account_type: Literal["asset", "liability", "equity", "income", "expense"] = "asset"
    code: str = Field(default="", max_length=24)
    subtype: str = Field(default="general", max_length=40)
    currency: str | None = None
    opening_balance_cents: int = 0
    workspace_id: int = 1


class AccountUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=24)
    subtype: str | None = Field(default=None, max_length=40)
    opening_balance_cents: int | None = None
    archived: bool | None = None


class SplitLineRequest(BaseModel):
    account_name: str = Field(..., min_length=1, max_length=120)
    account_type: Literal["asset", "liability", "equity", "income", "expense"] | None = None
    category: str = ""
    memo: str = ""
    signed_cents: int


class SplitEntryCreateRequest(BaseModel):
    description: str = Field(..., min_length=1, max_length=240)
    splits: list[SplitLineRequest] = Field(..., min_length=2)
    entry_date: str | None = None
    currency: str | None = None
    workspace_id: int = 1
    payee: str = ""
    tags: str = ""
    kind: Literal["income", "expense", "transfer"] = "expense"


class ReconcileStatusRequest(BaseModel):
    status: Literal["uncleared", "cleared", "reconciled"]


class ReconcileAccountRequest(BaseModel):
    workspace_id: int = 1
    account_name: str = Field(..., min_length=1)
    statement_date: str = Field(..., min_length=8)
    statement_balance_cents: int
    entry_ids: list[int] | None = None


class BudgetUpsertRequest(BaseModel):
    workspace_id: int = 1
    month_ym: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    category: str = Field(..., min_length=1, max_length=120)
    budget_cents: int = Field(..., ge=0)
    rollover: bool = False
    notes: str = ""


class RuleCreateRequest(BaseModel):
    workspace_id: int = 1
    name: str = Field(..., min_length=1, max_length=120)
    pattern: str = Field(..., min_length=1, max_length=160)
    match_field: Literal["description", "payee"] = "description"
    match_type: Literal["contains", "starts_with", "regex"] = "contains"
    set_category: str = ""
    set_account: str = ""
    set_kind: str = ""
    set_tags: str = ""
    priority: int = 100


class ImportCommitRequest(BaseModel):
    workspace_id: int = 1
    source_filename: str = "statement.csv"
    rows: list[dict[str, Any]] = Field(default_factory=list)


class RecurringCreateRequest(BaseModel):
    workspace_id: int = 1
    title: str = Field(..., min_length=1, max_length=160)
    kind: Literal["income", "expense", "transfer"] = "expense"
    amount_cents: int = Field(..., gt=0)
    category: str = "General"
    account: str = "Bank"
    counter_account: str = ""
    payee: str = ""
    frequency: Literal["weekly", "biweekly", "monthly", "quarterly", "yearly"] = "monthly"
    next_due_date: str | None = None
    auto_remind: bool = False


class PostDueRequest(BaseModel):
    workspace_id: int = 1
    as_of_date: str | None = None


class FxRateUpsertRequest(BaseModel):
    workspace_id: int = 1
    from_currency: str = Field(..., min_length=3, max_length=6)
    to_currency: str = Field(..., min_length=3, max_length=6)
    rate: float | None = Field(default=None, gt=0)
    rate_micros: int | None = Field(default=None, gt=0)
    effective_date: str | None = None
    notes: str = ""


class PeriodCloseRequest(BaseModel):
    workspace_id: int = 1
    period_ym: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    notes: str = ""


class PublishReportRequest(BaseModel):
    workspace_id: int = 1
    date_from: str | None = None
    date_to: str | None = None


def build_ledger_advanced_router(
    ledger: LedgerService,
    undo: UndoManager,
    *,
    documents: DocumentsService | None = None,
    decks: DecksService | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/ledger", tags=["ledger-advanced"])
    reports = LedgerReportsService(ledger)
    automation = LedgerAutomationService(ledger.db, ledger)
    advanced = LedgerAdvancedService(
        ledger.db,
        ledger,
        reports,
        automation,
        documents=documents,
        decks=decks,
    )

    # ------------------------------------------------------------------
    # Chart of Accounts
    # ------------------------------------------------------------------
    @router.get("/accounts")
    def list_accounts(
        workspace_id: int = Query(default=1),
        include_archived: bool = Query(default=False),
    ) -> dict[str, Any]:
        return {
            "accounts": ledger.list_accounts(
                workspace_id=workspace_id,
                include_archived=include_archived,
                with_balances=True,
            )
        }

    @router.post("/accounts", status_code=201)
    def create_account(req: AccountCreateRequest) -> dict[str, Any]:
        try:
            acct = ledger.create_account(
                name=req.name,
                account_type=req.account_type,
                code=req.code,
                subtype=req.subtype,
                currency=req.currency,
                opening_balance_cents=req.opening_balance_cents,
                workspace_id=req.workspace_id,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"account": acct}

    @router.patch("/accounts/{id}")
    def update_account(id: int, req: AccountUpdateRequest) -> dict[str, Any]:
        updated = ledger.update_account(id, **req.model_dump(exclude_none=True))
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Ledger account #{id} not found.")
        return {"account": updated}

    # ------------------------------------------------------------------
    # Filterable Register Query & Balanced Double-Entry Splits
    # ------------------------------------------------------------------
    @router.get("/entries/query")
    def query_entries(
        workspace_id: int = Query(default=1),
        q: str = Query(default=""),
        date_from: str = Query(default=""),
        date_to: str = Query(default=""),
        account: str = Query(default=""),
        category: str = Query(default=""),
        kind: str = Query(default=""),
        reconcile_status: str = Query(default=""),
        tag: str = Query(default=""),
        include_reversed: bool = Query(default=True),
        sort_by: str = Query(default="entry_date"),
        sort_dir: str = Query(default="desc"),
    ) -> dict[str, Any]:
        entries = ledger.query_entries(
            workspace_id=workspace_id,
            q=q,
            date_from=date_from,
            date_to=date_to,
            account=account,
            category=category,
            kind=kind,
            reconcile_status=reconcile_status,
            tag=tag,
            include_reversed=include_reversed,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        return {"entries": entries, "count": len(entries)}

    @router.post("/entries/split", status_code=201)
    def record_split_entry(req: SplitEntryCreateRequest) -> dict[str, Any]:
        try:
            entry = ledger.record_split_entry(
                description=req.description,
                splits=[s.model_dump(exclude_none=True) for s in req.splits],
                entry_date=req.entry_date,
                currency=req.currency,
                workspace_id=req.workspace_id,
                payee=req.payee,
                tags=req.tags,
                kind=req.kind,
                record_undo=True,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": entry, "undo_id": entry.get("undo_id")}

    # ------------------------------------------------------------------
    # Statement Reconciliation
    # ------------------------------------------------------------------
    @router.patch("/entries/{id}/status")
    def update_reconcile_status(id: int, req: ReconcileStatusRequest) -> dict[str, Any]:
        try:
            updated = ledger.set_reconcile_status(id, req.status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Ledger entry #{id} not found.")
        return {"entry": updated}

    @router.post("/reconcile")
    def reconcile_account(req: ReconcileAccountRequest) -> dict[str, Any]:
        try:
            rec = ledger.reconcile_account(
                workspace_id=req.workspace_id,
                account_name=req.account_name,
                statement_date=req.statement_date,
                statement_balance_cents=req.statement_balance_cents,
                entry_ids=req.entry_ids,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"reconciliation": rec}

    # ------------------------------------------------------------------
    # Monthly Category Budgets & Rollover
    # ------------------------------------------------------------------
    @router.get("/budgets")
    def get_budgets(
        workspace_id: int = Query(default=1),
        month_ym: str = Query(default="", pattern=r"^(\d{4}-\d{2})?$"),
    ) -> dict[str, Any]:
        ym = month_ym.strip() or datetime.now().strftime("%Y-%m")
        return ledger.get_budget_progress(workspace_id=workspace_id, month_ym=ym)

    @router.post("/budgets", status_code=201)
    def upsert_budget(req: BudgetUpsertRequest) -> dict[str, Any]:
        try:
            budget = ledger.upsert_budget(
                workspace_id=req.workspace_id,
                month_ym=req.month_ym,
                category=req.category,
                budget_cents=req.budget_cents,
                rollover=req.rollover,
                notes=req.notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"budget": budget}

    @router.delete("/budgets/{id}")
    def delete_budget(id: int) -> dict[str, Any]:
        if not ledger.delete_budget(id):
            raise HTTPException(status_code=404, detail=f"Budget #{id} not found.")
        return {"deleted": True, "id": id}

    # ------------------------------------------------------------------
    # File-Backed Receipt Vault (`/receipts/{filename}`)
    # ------------------------------------------------------------------
    @router.post("/entries/{id}/receipt")
    async def attach_receipt(id: int, file: UploadFile = File(...)) -> dict[str, Any]:
        raw = await read_upload_limited(file, MAX_MEDIA_UPLOAD_BYTES, "Uploaded receipt")
        try:
            updated = ledger.attach_receipt(id, raw, file.filename or "receipt.png")
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"entry": updated}

    @router.delete("/entries/{id}/receipt")
    def remove_receipt(id: int) -> dict[str, Any]:
        try:
            updated = ledger.remove_receipt(id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Ledger entry #{id} not found.")
        return {"entry": updated}

    # ------------------------------------------------------------------
    # Phase 9: Deterministic Financial Statements & Monthly Trends
    # ------------------------------------------------------------------
    @router.get("/reports/income-statement")
    def report_income_statement(
        workspace_id: int = Query(default=1),
        date_from: str | None = Query(default=None),
        date_to: str | None = Query(default=None),
        compare_prev: bool = Query(default=True),
    ) -> dict[str, Any]:
        return reports.income_statement(
            workspace_id=workspace_id,
            date_from=date_from,
            date_to=date_to,
            compare_prev=compare_prev,
        )

    @router.get("/reports/balance-sheet")
    def report_balance_sheet(
        workspace_id: int = Query(default=1),
        as_of_date: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return reports.balance_sheet(workspace_id=workspace_id, as_of_date=as_of_date)

    @router.get("/reports/cash-flow")
    def report_cash_flow(
        workspace_id: int = Query(default=1),
        date_from: str | None = Query(default=None),
        date_to: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return reports.cash_flow_statement(
            workspace_id=workspace_id,
            date_from=date_from,
            date_to=date_to,
        )

    @router.get("/reports/trial-balance")
    def report_trial_balance(
        workspace_id: int = Query(default=1),
        as_of_date: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return reports.trial_balance(workspace_id=workspace_id, as_of_date=as_of_date)

    @router.get("/reports/trends")
    def report_monthly_trends(
        workspace_id: int = Query(default=1),
        months: int = Query(default=6, ge=3, le=24),
    ) -> dict[str, Any]:
        return reports.monthly_trends(workspace_id=workspace_id, months=months)

    # ------------------------------------------------------------------
    # Phase 9: Auto-Categorization Rules & Duplicate-Safe Bank Importer
    # ------------------------------------------------------------------
    @router.get("/rules")
    def list_rules(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {"rules": automation.list_rules(workspace_id=workspace_id)}

    @router.post("/rules", status_code=201)
    def create_rule(req: RuleCreateRequest) -> dict[str, Any]:
        try:
            rule = automation.create_rule(**req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"rule": rule}

    @router.delete("/rules/{id}")
    def delete_rule(id: int) -> dict[str, Any]:
        if not automation.delete_rule(id):
            raise HTTPException(status_code=404, detail=f"Rule #{id} not found.")
        return {"deleted": True, "id": id}

    @router.post("/import/preview")
    async def preview_statement_import(
        file: UploadFile = File(...),
        workspace_id: int = Form(default=1),
        default_account: str = Form(default="Bank"),
    ) -> dict[str, Any]:
        raw = await read_upload_limited(file, MAX_DEFAULT_UPLOAD_BYTES, "Bank statement")
        try:
            return automation.preview_import(
                workspace_id=workspace_id,
                raw_bytes=raw,
                filename=file.filename or "statement.csv",
                default_account=default_account,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/import/commit", status_code=201)
    def commit_statement_import(req: ImportCommitRequest) -> dict[str, Any]:
        try:
            return automation.commit_import(
                workspace_id=req.workspace_id,
                rows=req.rows,
                source_filename=req.source_filename,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # Phase 9: Recurring Schedules & 30/60/90-Day Cash-Flow Forecast
    # ------------------------------------------------------------------
    @router.get("/recurring")
    def list_recurring(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {"items": automation.list_recurring(workspace_id=workspace_id)}

    @router.post("/recurring", status_code=201)
    def create_recurring(req: RecurringCreateRequest) -> dict[str, Any]:
        try:
            item = automation.create_recurring(**req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"item": item}

    @router.delete("/recurring/{id}")
    def delete_recurring(id: int) -> dict[str, Any]:
        if not automation.delete_recurring(id):
            raise HTTPException(status_code=404, detail=f"Recurring schedule #{id} not found.")
        return {"deleted": True, "id": id}

    @router.post("/recurring/post-due")
    def post_due_recurring(req: PostDueRequest) -> dict[str, Any]:
        try:
            return automation.post_due_recurring(
                workspace_id=req.workspace_id,
                as_of_date=req.as_of_date,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/forecast")
    def get_cashflow_forecast(
        workspace_id: int = Query(default=1),
        days: int = Query(default=90, ge=7, le=365),
        monthly_income_delta_cents: int = Query(default=0),
        monthly_expense_delta_cents: int = Query(default=0),
    ) -> dict[str, Any]:
        return automation.cashflow_forecast(
            workspace_id=workspace_id,
            days=days,
            monthly_income_delta_cents=monthly_income_delta_cents,
            monthly_expense_delta_cents=monthly_expense_delta_cents,
        )

    # ------------------------------------------------------------------
    # Phase 9: Live-Formula Excel (.xlsx) & CSV Exports
    # ------------------------------------------------------------------
    @router.get("/export/xlsx")
    def export_ledger_xlsx(
        workspace_id: int = Query(default=1),
        date_from: str | None = Query(default=None),
        date_to: str | None = Query(default=None),
    ) -> Response:
        data, filename = export_excel_workbook_bytes(
            ledger,
            reports,
            workspace_id=workspace_id,
            date_from=date_from,
            date_to=date_to,
        )
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @router.get("/export/csv")
    def export_ledger_csv(workspace_id: int = Query(default=1)) -> Response:
        data, filename = export_csv_bytes(ledger, workspace_id=workspace_id)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ------------------------------------------------------------------
    # Phase 10: Offline Multi-Currency FX, Fiscal Period Close & Publishing
    # ------------------------------------------------------------------
    @router.get("/fx")
    def list_fx_rates(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {"rates": advanced.list_fx_rates(workspace_id=workspace_id)}

    @router.post("/fx", status_code=201)
    def upsert_fx_rate(req: FxRateUpsertRequest) -> dict[str, Any]:
        try:
            rate = advanced.set_fx_rate(**req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"rate": rate}

    @router.delete("/fx/{id}")
    def delete_fx_rate(id: int) -> dict[str, Any]:
        if not advanced.delete_fx_rate(id):
            raise HTTPException(status_code=404, detail=f"FX rate #{id} not found.")
        return {"deleted": True, "id": id}

    @router.get("/fx/consolidated")
    def get_fx_consolidated(
        workspace_id: int = Query(default=1),
        base_currency: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return advanced.consolidated_summary(workspace_id=workspace_id, base_currency=base_currency)

    @router.get("/periods")
    def list_closed_periods(workspace_id: int = Query(default=1)) -> dict[str, Any]:
        return {
            "periods": advanced.list_closed_periods(workspace_id=workspace_id),
            "latest_lock_date": advanced.latest_lock_date(workspace_id=workspace_id),
        }

    @router.post("/periods/close", status_code=201)
    def close_period(req: PeriodCloseRequest) -> dict[str, Any]:
        try:
            period = advanced.close_period(
                workspace_id=req.workspace_id,
                period_ym=req.period_ym,
                notes=req.notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"period": period}

    @router.delete("/periods/{period_ym}")
    def reopen_period(period_ym: str, workspace_id: int = Query(default=1)) -> dict[str, Any]:
        if not advanced.reopen_period(period_ym=period_ym, workspace_id=workspace_id):
            raise HTTPException(status_code=404, detail=f"Closed period '{period_ym}' not found.")
        return {"reopened": True, "period_ym": period_ym}

    @router.post("/publish/word", status_code=201)
    def publish_to_word(req: PublishReportRequest) -> dict[str, Any]:
        try:
            doc = advanced.publish_report_to_word(
                workspace_id=req.workspace_id,
                date_from=req.date_from,
                date_to=req.date_to,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return {"document": doc}

    @router.post("/publish/slides", status_code=201)
    def publish_to_slides(req: PublishReportRequest) -> dict[str, Any]:
        try:
            deck = advanced.publish_report_to_slides(
                workspace_id=req.workspace_id,
                date_from=req.date_from,
                date_to=req.date_to,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return {"deck": deck}

    return router
