"""
Dataset Management page for EduPro Analytics.

Provides full CRUD workflows (Add, Edit, Delete with confirmation, Search)
for Users, Instructors (Teachers), Courses, and Transactions with automatic
unique ID generation, field validation, foreign-key integrity enforcement,
persistent Excel saving, and CSV/Excel template exports.
"""

from pathlib import Path
import pandas as pd
import streamlit as st

from config import (
    COMPLETE_DATASET_PATH,
    COURSE_LEVEL_OPTIONS,
    COURSE_TYPE_OPTIONS,
    DATA_TEMPLATE_PATH,
    GENDER_OPTIONS,
    PAYMENT_METHOD_OPTIONS,
    SYNTHETIC_DEMO_PATH,
)
from data_entry import (
    add_sheet_record,
    create_complete_data_template,
    delete_sheet_record,
    get_record_dependencies,
    next_record_id,
    search_sheet_records,
    update_sheet_record,
)
from data_loader import create_synthetic_demo_workbook
from ui_helpers import (
    get_active_sheets,
    get_validation_config,
    inject_custom_css,
    render_page_header,
    render_sidebar_controls,
    render_synthetic_banner,
    sanitize_sheets_for_public_export,
    set_active_sheets,
)
from utils import dataframe_to_csv_bytes, is_blank, mask_users_dataframe, workbooks_to_excel_bytes


def _safe_float(value: object, default: float = 0.0) -> float:
    """Convert value to float safely, returning default when blank or NaN."""
    num = pd.to_numeric(value, errors="coerce")
    return default if pd.isna(num) else float(num)


def _safe_int(value: object, default: int = 0) -> int:
    """Convert value to int safely, returning default when blank or NaN."""
    num = pd.to_numeric(value, errors="coerce")
    return default if pd.isna(num) else int(num)


def _save_and_notify(ok: bool, messages: list[str], updated_sheets: dict[str, pd.DataFrame]) -> None:
    """Persist updated sheets on success and refresh the Streamlit app."""
    if ok:
        set_active_sheets(updated_sheets, persist_real=True)
        for msg in messages:
            st.success(msg)
        st.rerun()
    else:
        for msg in messages:
            st.error(msg)


def render_page() -> None:
    """Render the Dataset Management page."""
    render_page_header(
        "Dataset Management",
        "Add, edit, search, and safely delete records with schema validation and persistent storage.",
    )
    render_synthetic_banner("Dataset Management (Edits to synthetic records update data/synthetic/*.csv; data/original/ is never modified)")
    sheets = get_active_sheets()
    cfg = get_validation_config()

    # Ensure template and demo files exist on disk for download
    if not Path(DATA_TEMPLATE_PATH).exists():
        create_complete_data_template()
    if not Path(SYNTHETIC_DEMO_PATH).exists():
        create_synthetic_demo_workbook()

    with st.expander("Workbook & Template Downloads", expanded=False):
        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "Download EduPro_Complete_Dataset.xlsx",
            data=lambda: workbooks_to_excel_bytes(sanitize_sheets_for_public_export(sheets)),
            file_name="EduPro_Complete_Dataset.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        with open(DATA_TEMPLATE_PATH, "rb") as f:
            d2.download_button(
                "Download EduPro_Data_Template.xlsx",
                data=f.read(),
                file_name="EduPro_Data_Template.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with open(SYNTHETIC_DEMO_PATH, "rb") as f:
            d3.download_button(
                "Download EduPro_Synthetic_Demo_Data.xlsx",
                data=f.read(),
                file_name="EduPro_Synthetic_Demo_Data.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

    tab_users, tab_teachers, tab_courses, tab_tx = st.tabs(
        ["Users", "Instructors (Teachers)", "Courses", "Transactions"]
    )

    # ---------------- TAB 1: USERS ----------------
    with tab_users:
        users_df = sheets["Users"]
        c_add, c_edit, c_del = st.columns(3)

        with c_add:
            st.subheader("Add User")
            suggested_uid = next_record_id(sheets, "Users")
            with st.form("add_user_form", clear_on_submit=True):
                uid = st.text_input("UserID (Auto-generated)", value=suggested_uid)
                uname = st.text_input("UserName")
                uage = st.number_input("Age", min_value=int(cfg.age_min), max_value=int(cfg.age_max), value=24)
                ugender = st.selectbox("Gender", options=GENDER_OPTIONS)
                uemail = st.text_input("Email")
                if st.form_submit_button("Add User", type="primary"):
                    rec = {"UserID": uid, "UserName": uname, "Age": int(uage), "Gender": ugender, "Email": uemail}
                    ok, msgs, upd = add_sheet_record(sheets, "Users", rec, config=cfg)
                    _save_and_notify(ok, msgs, upd)

        with c_edit:
            st.subheader("Edit User")
            user_ids = users_df["UserID"].dropna().astype(str).tolist() if not users_df.empty else []
            if not user_ids:
                st.info("No users available to edit.")
            else:
                sel_uid = st.selectbox("Select UserID to Edit", options=user_ids, key="edit_user_select")
                row = users_df[users_df["UserID"].astype(str) == sel_uid].iloc[0]
                with st.form("edit_user_form"):
                    e_uname = st.text_input("UserName", value=str(row.get("UserName", "")))
                    cur_age = _safe_int(row.get("Age"), 25)
                    cur_age = max(int(cfg.age_min), min(int(cfg.age_max), cur_age))
                    e_age = st.number_input("Age", min_value=int(cfg.age_min), max_value=int(cfg.age_max), value=cur_age)
                    cur_g = str(row.get("Gender", GENDER_OPTIONS[0]))
                    g_opts = GENDER_OPTIONS if cur_g in GENDER_OPTIONS else [cur_g] + GENDER_OPTIONS
                    e_gender = st.selectbox("Gender", options=g_opts, index=g_opts.index(cur_g))
                    e_email = st.text_input("Email", value=str(row.get("Email", "")))
                    if st.form_submit_button("Save User Changes"):
                        ok, msgs, upd = update_sheet_record(
                            sheets,
                            "Users",
                            sel_uid,
                            {"UserName": e_uname, "Age": int(e_age), "Gender": e_gender, "Email": e_email},
                            config=cfg,
                        )
                        _save_and_notify(ok, msgs, upd)

        with c_del:
            st.subheader("Delete User")
            if not user_ids:
                st.info("No users available to delete.")
            else:
                del_uid = st.selectbox("Select UserID to Delete", options=user_ids, key="del_user_select")
                deps = get_record_dependencies(sheets, "Users", del_uid)
                if deps:
                    st.warning("Linked records: " + ", ".join(f"{k}: {v}" for k, v in deps.items()))
                cascade_u = st.checkbox("Cascade / unlink dependent records", key="del_user_cascade")
                confirm_u = st.checkbox(f"Confirm permanent deletion of {del_uid}", key="del_user_confirm")
                if st.button("Delete User", key="del_user_btn", disabled=not confirm_u):
                    ok, msgs, upd = delete_sheet_record(
                        sheets, "Users", del_uid, allow_orphan_cascade=cascade_u
                    )
                    _save_and_notify(ok, msgs, upd)

        st.divider()
        u_search = st.text_input("Search Users (ID, Age, Gender)", key="mgmt_user_search")
        u_filtered = search_sheet_records(users_df, u_search)
        u_masked = mask_users_dataframe(u_filtered)
        st.dataframe(u_masked.head(300), use_container_width=True, hide_index=True)
        st.download_button(
            "Download Masked Users CSV",
            data=dataframe_to_csv_bytes(u_masked),
            file_name="edupro_users_masked.csv",
            mime="text/csv",
        )

    # ---------------- TAB 2: TEACHERS ----------------
    with tab_teachers:
        teachers_df = sheets["Teachers"]
        user_id_options = ["(Unmapped / Independent Instructor)"] + (
            sheets["Users"]["UserID"].dropna().astype(str).tolist() if not sheets["Users"].empty else []
        )
        existing_expertise = sorted(teachers_df["Expertise"].dropna().astype(str).unique().tolist()) if not teachers_df.empty else []

        t_add, t_edit, t_del = st.columns(3)

        with t_add:
            st.subheader("Add Instructor")
            suggested_tid = next_record_id(sheets, "Teachers")
            with st.form("add_teacher_form", clear_on_submit=True):
                tid = st.text_input("TeacherID (Auto-generated)", value=suggested_tid)
                mapped_uid_choice = st.selectbox("Confirmed UserID Mapping (Optional)", options=user_id_options)
                tname = st.text_input("TeacherName")
                tage = st.number_input("Age", min_value=int(cfg.age_min), max_value=int(cfg.age_max), value=35)
                tgender = st.selectbox("Gender", options=GENDER_OPTIONS)
                exp_choice = st.selectbox("Expertise (Select or Choose Custom)", options=existing_expertise + ["Other / Custom"])
                custom_exp = st.text_input("Custom Expertise (if Other / Custom)")
                has_exp = st.checkbox("Include YearsOfExperience now", value=True)
                texp = st.number_input("YearsOfExperience", min_value=int(cfg.experience_min), max_value=int(cfg.experience_max), value=5)
                has_rat = st.checkbox("Include TeacherRating now", value=False)
                trat = st.number_input("TeacherRating", min_value=float(cfg.rating_min), max_value=float(cfg.rating_max), value=4.0, step=0.05)

                if st.form_submit_button("Add Instructor", type="primary"):
                    final_exp = custom_exp.strip() if exp_choice == "Other / Custom" else exp_choice
                    final_uid = pd.NA if mapped_uid_choice.startswith("(Unmapped") else mapped_uid_choice
                    rec = {
                        "TeacherID": tid,
                        "UserID": final_uid,
                        "TeacherName": tname,
                        "Age": int(tage),
                        "Gender": tgender,
                        "Expertise": final_exp,
                        "YearsOfExperience": int(texp) if has_exp else pd.NA,
                        "TeacherRating": round(float(trat), 2) if has_rat else pd.NA,
                    }
                    ok, msgs, upd = add_sheet_record(sheets, "Teachers", rec, config=cfg)
                    _save_and_notify(ok, msgs, upd)

        with t_edit:
            st.subheader("Edit Instructor")
            teacher_ids = teachers_df["TeacherID"].dropna().astype(str).tolist() if not teachers_df.empty else []
            if not teacher_ids:
                st.info("No instructors available to edit.")
            else:
                sel_tid = st.selectbox("Select TeacherID to Edit", options=teacher_ids, key="edit_teacher_select")
                row = teachers_df[teachers_df["TeacherID"].astype(str) == sel_tid].iloc[0]
                with st.form("edit_teacher_form"):
                    cur_uid = str(row.get("UserID")) if not is_blank(row.get("UserID")) else "(Unmapped / Independent Instructor)"
                    uid_idx = user_id_options.index(cur_uid) if cur_uid in user_id_options else 0
                    e_uid = st.selectbox("Confirmed UserID Mapping", options=user_id_options, index=uid_idx)
                    e_tname = st.text_input("TeacherName", value=str(row.get("TeacherName", "")))
                    cur_tage = _safe_int(row.get("Age"), 35)
                    e_tage = st.number_input("Age", min_value=int(cfg.age_min), max_value=int(cfg.age_max), value=max(int(cfg.age_min), min(int(cfg.age_max), cur_tage)))
                    cur_tg = str(row.get("Gender", GENDER_OPTIONS[0]))
                    tg_opts = GENDER_OPTIONS if cur_tg in GENDER_OPTIONS else [cur_tg] + GENDER_OPTIONS
                    e_tg = st.selectbox("Gender", options=tg_opts, index=tg_opts.index(cur_tg))
                    e_texpertise = st.text_input("Expertise", value=str(row.get("Expertise", "")))
                    exp_val = pd.to_numeric(row.get("YearsOfExperience"), errors="coerce")
                    e_exp_str = st.text_input("YearsOfExperience (blank if unknown)", value="" if pd.isna(exp_val) else str(int(exp_val)))
                    rat_val = pd.to_numeric(row.get("TeacherRating"), errors="coerce")
                    e_rat_str = st.text_input("TeacherRating (blank if unknown)", value="" if pd.isna(rat_val) else str(round(float(rat_val), 2)))

                    if st.form_submit_button("Save Instructor Changes"):
                        final_uid = pd.NA if e_uid.startswith("(Unmapped") else e_uid
                        ok, msgs, upd = update_sheet_record(
                            sheets,
                            "Teachers",
                            sel_tid,
                            {
                                "UserID": final_uid,
                                "TeacherName": e_tname,
                                "Age": int(e_tage),
                                "Gender": e_tg,
                                "Expertise": e_texpertise,
                                "YearsOfExperience": pd.NA if is_blank(e_exp_str) else e_exp_str,
                                "TeacherRating": pd.NA if is_blank(e_rat_str) else e_rat_str,
                            },
                            config=cfg,
                        )
                        _save_and_notify(ok, msgs, upd)

        with t_del:
            st.subheader("Delete Instructor")
            if not teacher_ids:
                st.info("No instructors available to delete.")
            else:
                del_tid = st.selectbox("Select TeacherID to Delete", options=teacher_ids, key="del_teacher_select")
                deps = get_record_dependencies(sheets, "Teachers", del_tid)
                if deps:
                    st.warning("Linked records: " + ", ".join(f"{k}: {v}" for k, v in deps.items()))
                cascade_t = st.checkbox("Cascade delete dependent transactions", key="del_teacher_cascade")
                confirm_t = st.checkbox(f"Confirm permanent deletion of {del_tid}", key="del_teacher_confirm")
                if st.button("Delete Instructor", key="del_teacher_btn", disabled=not confirm_t):
                    ok, msgs, upd = delete_sheet_record(
                        sheets, "Teachers", del_tid, allow_orphan_cascade=cascade_t
                    )
                    _save_and_notify(ok, msgs, upd)

        st.divider()
        t_search = st.text_input("Search Instructors", key="mgmt_teacher_search")
        t_filtered = search_sheet_records(teachers_df, t_search)
        st.dataframe(t_filtered, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Instructors CSV",
            data=dataframe_to_csv_bytes(t_filtered),
            file_name="edupro_instructors.csv",
            mime="text/csv",
        )

    # ---------------- TAB 3: COURSES ----------------
    with tab_courses:
        courses_df = sheets["Courses"]
        existing_cats = sorted(courses_df["CourseCategory"].dropna().astype(str).unique().tolist()) if not courses_df.empty else []

        ca_col, ce_col, cd_col = st.columns(3)

        with ca_col:
            st.subheader("Add Course")
            suggested_cid = next_record_id(sheets, "Courses")
            with st.form("add_course_form", clear_on_submit=True):
                cid = st.text_input("CourseID (Auto-generated)", value=suggested_cid)
                cname = st.text_input("CourseName")
                cat_choice = st.selectbox("CourseCategory", options=existing_cats + ["Other / Custom"])
                custom_cat = st.text_input("Custom Category (if Other / Custom)")
                clevel = st.selectbox("CourseLevel", options=COURSE_LEVEL_OPTIONS)
                ctype = st.selectbox("CourseType", options=COURSE_TYPE_OPTIONS)
                cprice = st.number_input("CoursePrice", min_value=0.0, value=0.0, step=10.0)
                cdur = st.number_input("CourseDuration (hours)", min_value=0.0, value=10.0, step=1.0)
                has_crat = st.checkbox("Include CourseRating now", value=False)
                crat = st.number_input("CourseRating", min_value=float(cfg.rating_min), max_value=float(cfg.rating_max), value=4.0, step=0.05)

                if st.form_submit_button("Add Course", type="primary"):
                    final_cat = custom_cat.strip() if cat_choice == "Other / Custom" else cat_choice
                    rec = {
                        "CourseID": cid,
                        "CourseName": cname,
                        "CourseCategory": final_cat,
                        "CourseType": ctype,
                        "CourseLevel": clevel,
                        "CoursePrice": round(float(cprice), 2),
                        "CourseDuration": round(float(cdur), 2),
                        "CourseRating": round(float(crat), 2) if has_crat else pd.NA,
                    }
                    ok, msgs, upd = add_sheet_record(sheets, "Courses", rec, config=cfg)
                    _save_and_notify(ok, msgs, upd)

        with ce_col:
            st.subheader("Edit Course")
            course_ids = courses_df["CourseID"].dropna().astype(str).tolist() if not courses_df.empty else []
            if not course_ids:
                st.info("No courses available to edit.")
            else:
                sel_cid = st.selectbox("Select CourseID to Edit", options=course_ids, key="edit_course_select")
                row = courses_df[courses_df["CourseID"].astype(str) == sel_cid].iloc[0]
                with st.form("edit_course_form"):
                    e_cname = st.text_input("CourseName", value=str(row.get("CourseName", "")))
                    e_cat = st.text_input("CourseCategory", value=str(row.get("CourseCategory", "")))
                    cur_lvl = str(row.get("CourseLevel", COURSE_LEVEL_OPTIONS[0]))
                    lvl_opts = COURSE_LEVEL_OPTIONS if cur_lvl in COURSE_LEVEL_OPTIONS else [cur_lvl] + COURSE_LEVEL_OPTIONS
                    e_lvl = st.selectbox("CourseLevel", options=lvl_opts, index=lvl_opts.index(cur_lvl))
                    cur_type = str(row.get("CourseType", "Free")) if not is_blank(row.get("CourseType")) else "Free"
                    type_opts = COURSE_TYPE_OPTIONS if cur_type in COURSE_TYPE_OPTIONS else [cur_type] + COURSE_TYPE_OPTIONS
                    e_type = st.selectbox("CourseType", options=type_opts, index=type_opts.index(cur_type))
                    e_price = st.number_input("CoursePrice", min_value=0.0, value=_safe_float(row.get("CoursePrice"), 0.0), step=10.0)
                    e_dur = st.number_input("CourseDuration", min_value=0.0, value=_safe_float(row.get("CourseDuration"), 0.0), step=1.0)
                    crat_val = pd.to_numeric(row.get("CourseRating"), errors="coerce")
                    e_rat_str = st.text_input("CourseRating (blank if unknown)", value="" if pd.isna(crat_val) else str(round(float(crat_val), 2)))

                    if st.form_submit_button("Save Course Changes"):
                        ok, msgs, upd = update_sheet_record(
                            sheets,
                            "Courses",
                            sel_cid,
                            {
                                "CourseName": e_cname,
                                "CourseCategory": e_cat,
                                "CourseLevel": e_lvl,
                                "CourseType": e_type,
                                "CoursePrice": round(float(e_price), 2),
                                "CourseDuration": round(float(e_dur), 2),
                                "CourseRating": pd.NA if is_blank(e_rat_str) else e_rat_str,
                            },
                            config=cfg,
                        )
                        _save_and_notify(ok, msgs, upd)

        with cd_col:
            st.subheader("Delete Course")
            if not course_ids:
                st.info("No courses available to delete.")
            else:
                del_cid = st.selectbox("Select CourseID to Delete", options=course_ids, key="del_course_select")
                deps = get_record_dependencies(sheets, "Courses", del_cid)
                if deps:
                    st.warning("Linked records: " + ", ".join(f"{k}: {v}" for k, v in deps.items()))
                cascade_c = st.checkbox("Cascade delete dependent transactions", key="del_course_cascade")
                confirm_c = st.checkbox(f"Confirm permanent deletion of {del_cid}", key="del_course_confirm")
                if st.button("Delete Course", key="del_course_btn", disabled=not confirm_c):
                    ok, msgs, upd = delete_sheet_record(
                        sheets, "Courses", del_cid, allow_orphan_cascade=cascade_c
                    )
                    _save_and_notify(ok, msgs, upd)

        st.divider()
        c_search = st.text_input("Search Courses", key="mgmt_course_search")
        c_filtered = search_sheet_records(courses_df, c_search)
        st.dataframe(c_filtered, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Courses CSV",
            data=dataframe_to_csv_bytes(c_filtered),
            file_name="edupro_courses.csv",
            mime="text/csv",
        )

    # ---------------- TAB 4: TRANSACTIONS ----------------
    with tab_tx:
        tx_df = sheets["Transactions"]
        valid_cids = sheets["Courses"]["CourseID"].dropna().astype(str).tolist() if not sheets["Courses"].empty else []
        valid_tids = sheets["Teachers"]["TeacherID"].dropna().astype(str).tolist() if not sheets["Teachers"].empty else []
        valid_uids = ["(Optional / Unlinked)"] + (
            sheets["Users"]["UserID"].dropna().astype(str).tolist() if not sheets["Users"].empty else []
        )

        xa_col, xe_col, xd_col = st.columns(3)

        with xa_col:
            st.subheader("Add Transaction")
            if not valid_cids or not valid_tids:
                st.warning("Add at least one Course and one Instructor before creating transactions.")
            else:
                suggested_txid = next_record_id(sheets, "Transactions")
                with st.form("add_tx_form", clear_on_submit=True):
                    txid = st.text_input("TransactionID (Auto-generated)", value=suggested_txid)
                    tx_uid = st.selectbox("UserID (Optional)", options=valid_uids)
                    tx_cid = st.selectbox("CourseID (Validated)", options=valid_cids)
                    tx_tid = st.selectbox("TeacherID (Validated)", options=valid_tids)
                    tx_date = st.date_input("TransactionDate")
                    tx_amt = st.number_input("Amount", min_value=0.0, value=0.0, step=10.0)
                    tx_pay = st.selectbox("PaymentMethod", options=PAYMENT_METHOD_OPTIONS)
                    if st.form_submit_button("Add Transaction", type="primary"):
                        rec = {
                            "TransactionID": txid,
                            "UserID": pd.NA if tx_uid.startswith("(Optional") else tx_uid,
                            "CourseID": tx_cid,
                            "TeacherID": tx_tid,
                            "TransactionDate": pd.Timestamp(tx_date),
                            "Amount": round(float(tx_amt), 2),
                            "PaymentMethod": tx_pay,
                        }
                        ok, msgs, upd = add_sheet_record(sheets, "Transactions", rec, config=cfg)
                        _save_and_notify(ok, msgs, upd)

        with xe_col:
            st.subheader("Edit Transaction")
            tx_ids = tx_df["TransactionID"].dropna().astype(str).tolist() if not tx_df.empty else []
            if not tx_ids or not valid_cids or not valid_tids:
                st.info("No transactions available to edit.")
            else:
                sel_txid = st.selectbox("Select TransactionID to Edit", options=tx_ids[:2000], key="edit_tx_select")
                row = tx_df[tx_df["TransactionID"].astype(str) == sel_txid].iloc[0]
                with st.form("edit_tx_form"):
                    cur_u = str(row.get("UserID")) if not is_blank(row.get("UserID")) else "(Optional / Unlinked)"
                    e_uid = st.selectbox("UserID", options=valid_uids, index=valid_uids.index(cur_u) if cur_u in valid_uids else 0)
                    cur_c = str(row.get("CourseID", valid_cids[0]))
                    e_cid = st.selectbox("CourseID", options=valid_cids, index=valid_cids.index(cur_c) if cur_c in valid_cids else 0)
                    cur_t = str(row.get("TeacherID", valid_tids[0]))
                    e_tid = st.selectbox("TeacherID", options=valid_tids, index=valid_tids.index(cur_t) if cur_t in valid_tids else 0)
                    e_amt = st.number_input("Amount", min_value=0.0, value=_safe_float(row.get("Amount"), 0.0), step=10.0)
                    cur_pay = PAYMENT_METHOD_OPTIONS[0] if is_blank(row.get("PaymentMethod")) else str(row.get("PaymentMethod"))
                    pay_opts = PAYMENT_METHOD_OPTIONS if cur_pay in PAYMENT_METHOD_OPTIONS else [cur_pay] + PAYMENT_METHOD_OPTIONS
                    e_pay = st.selectbox("PaymentMethod", options=pay_opts, index=pay_opts.index(cur_pay))
                    if st.form_submit_button("Save Transaction Changes"):
                        ok, msgs, upd = update_sheet_record(
                            sheets,
                            "Transactions",
                            sel_txid,
                            {
                                "UserID": pd.NA if e_uid.startswith("(Optional") else e_uid,
                                "CourseID": e_cid,
                                "TeacherID": e_tid,
                                "Amount": round(float(e_amt), 2),
                                "PaymentMethod": e_pay,
                            },
                            config=cfg,
                        )
                        _save_and_notify(ok, msgs, upd)

        with xd_col:
            st.subheader("Delete Transaction")
            if not tx_ids:
                st.info("No transactions available to delete.")
            else:
                del_txid = st.selectbox("Select TransactionID to Delete", options=tx_ids[:2000], key="del_tx_select")
                confirm_tx = st.checkbox(f"Confirm permanent deletion of {del_txid}", key="del_tx_confirm")
                if st.button("Delete Transaction", key="del_tx_btn", disabled=not confirm_tx):
                    ok, msgs, upd = delete_sheet_record(sheets, "Transactions", del_txid)
                    _save_and_notify(ok, msgs, upd)

        st.divider()
        tx_search = st.text_input("Search Transactions", key="mgmt_tx_search")
        tx_filtered = search_sheet_records(tx_df, tx_search)
        st.dataframe(tx_filtered.head(300), use_container_width=True, hide_index=True)
        st.download_button(
            "Download Transactions CSV",
            data=dataframe_to_csv_bytes(tx_filtered),
            file_name="edupro_transactions.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    st.set_page_config(page_title="Dataset Management | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
