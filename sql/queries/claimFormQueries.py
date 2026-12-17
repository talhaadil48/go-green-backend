from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import json
import re
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2 import errors
from decimal import Decimal
import inspect
from fastapi import HTTPException
import json
from datetime import datetime,date,timedelta

def parse_date(d):
    if d and isinstance(d, str) and d.strip():  # non-empty string
        return datetime.strptime(d, "%Y-%m-%d").date()
    elif isinstance(d, datetime):
        return d.date()
    return None  # for None, empty string, or other invalid

class ClaimFormQueries:
    def __init__(self, conn):
        self.conn = conn

    def upsert_accident_claim(self, claim_id: str, data: dict) -> dict | None:
        updatable_columns = [
            "checklist_vd", "checklist_pi", "checklist_dvla", "checklist_badge", "checklist_recovery",
            "checklist_hire", "checklist_ni_no", "checklist_storage", "checklist_plate",
            "checklist_licence", "checklist_logbook",
            "date_of_claim", "accident_date", "accident_time", "accident_location", "accident_description",
            "owner_full_name", "owner_email", "owner_telephone", "owner_address",
            "owner_postcode", "owner_dob", "owner_ni_number", "owner_occupation",
            "driver_full_name", "driver_email", "driver_telephone", "driver_address",
            "driver_postcode", "driver_dob", "driver_ni_number", "driver_occupation",
            "client_vehicle_make", "client_vehicle_model", "client_registration",
            "client_policy_no", "client_cover_type", "client_policy_holder",
            "third_party_name", "third_party_email", "third_party_telephone",
            "third_party_address", "third_party_postcode", "third_party_dob",
            "third_party_ni_number", "third_party_occupation",
            "third_party_vehicle_make", "third_party_vehicle_model",
            "third_party_registration", "third_party_policy_no", "third_party_policy_holder",
            "fault_opinion", "fault_reason", "road_conditions", "weather_conditions",
            "witness1_name", "witness1_address", "witness1_postcode", "witness1_telephone",
            "witness2_name", "witness2_address", "witness2_postcode", "witness2_telephone",
            "loss_of_earnings", "employer_details",
            "print_name", "declaration_date", "client_signature",
            "circumstance_drawing", "direction_before_drawing", "direction_after_drawing"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]
        if not fields_to_update and claim_id not in data:
            return None

        changed_fields = []
        user_name = data.get("user_name", "Unknown")
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with self.conn.cursor() as cur:
                # 1. Check if entry already exists and get old values
                cur.execute("SELECT * FROM accident_claims WHERE claim_id = %(claim_id)s", {"claim_id": claim_id})
                old_row = cur.fetchone()
                record_exists = old_row is not None
                
                if record_exists:
                    columns = [desc[0] for desc in cur.description]
                    old_dict = dict(zip(columns, old_row))
                    
                    for col in fields_to_update:
                        old_val = old_dict.get(col)
                        new_val = data[col]
                        
                        if isinstance(old_val, (date, Decimal)):
                            old_val = str(old_val)
                        # Normalize empty strings to None for comparison to avoid false positives
                        comp_old = None if old_val == "" else old_val
                        comp_new = None if new_val == "" else new_val
                        
                        if comp_old != comp_new:
                            changed_fields.append(col)
                else:
                    changed_fields = [col for col in fields_to_update if data.get(col) is not None and data.get(col) != "" and data.get(col) != 'No' and data.get(col) != [] and data.get(col) != False]

                params = {"claim_id": claim_id, **{k: data[k] for k in fields_to_update}}

                if record_exists:
                    # 2a. UPDATE existing entry
                    if not changed_fields:
                        return old_dict # No changes to apply
                    set_clause = ", ".join(f"{col} = %({col})s" for col in fields_to_update)
                    query = f"""
                        UPDATE accident_claims 
                        SET {set_clause}
                        WHERE claim_id = %(claim_id)s
                        RETURNING *;
                    """
                else:
                    # 2b. INSERT new entry
                    insert_columns = ["claim_id"] + fields_to_update
                    if "user_name" in data:
                        insert_columns.append("user_name")
                        params["user_name"] = data["user_name"]
                    
                    values_placeholders = ", ".join(f"%({col})s" for col in insert_columns)
                    query = f"""
                        INSERT INTO accident_claims ({', '.join(insert_columns)})
                        VALUES ({values_placeholders})
                        RETURNING *;
                    """

                cur.execute(query, params)
                row = cur.fetchone()
                if row:
                    self.conn.commit()
                    if changed_fields:
                        self.insert_claim_change(claim_id, user_name, current_date, "RTA Form", changed_fields)
                    
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        except Exception as e:
            print(f"Error in upsert_accident_claim: {e}")
            self.conn.rollback()
            return None
        
    def upsert_pre_inspection_form(
        self,
        claim_id: str,
        data: dict,
        inspection_id: str = None
    ) -> dict | None:

        updatable_columns = [
            "condition_1", "condition_2", "condition_3", "condition_4", "condition_5",
            "condition_6", "condition_7", "condition_8", "condition_9", "condition_10",
            "condition_11", "condition_12", "condition_13", "condition_14", "condition_15",
            "condition_16", "condition_17", "condition_18", "condition_19", "condition_20",
            "condition_21", "condition_22", "condition_23", "condition_24", "condition_25",
            "condition_26", "condition_27", "condition_28", "condition_29", "condition_30",
            "date", "customer", "detailer", "order_number",
            "year", "make", "model",
            "notes", "recommendations",
            "customer_signature", "detailer_signature",
            "base_vehicle_image", "annotated_vehicle_image"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]

        changed_fields = []
        user_name = data.get("user_name", "Unknown")
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with self.conn.cursor() as cur:
                # 1. Check if entry already exists
                old_row = None
                record_exists = False
                if inspection_id:
                    cur.execute("SELECT * FROM pre_inspection_forms WHERE inspection_id = %(inspection_id)s", {"inspection_id": inspection_id})
                    old_row = cur.fetchone()
                    record_exists = old_row is not None
                
                if record_exists:
                    columns = [desc[0] for desc in cur.description]
                    old_dict = dict(zip(columns, old_row))
                    
                    for col in fields_to_update:
                        old_val = old_dict.get(col)
                        new_val = data[col]
                        
                        if isinstance(old_val, (date, Decimal)):
                            old_val = str(old_val)
                        
                        comp_old = None if old_val == "" else old_val
                        comp_new = None if new_val == "" else new_val
                        
                        if comp_old != comp_new:
                            changed_fields.append(col)
                else:
                    changed_fields = [col for col in fields_to_update if data.get(col) is not None and data.get(col) != "" and data.get(col) != 'No' and data.get(col) != [] and data.get(col) != False]

                params = {
                    "claim_id": claim_id,
                    **{col: data[col] for col in fields_to_update}
                }
                if inspection_id:
                    params["inspection_id"] = inspection_id

                if record_exists:
                    # 2a. UPDATE existing entry
                    if not changed_fields:
                        return old_dict
                    set_clause = ", ".join(f"{col} = %({col})s" for col in fields_to_update)
                    query = f"""
                        UPDATE pre_inspection_forms
                        SET {set_clause}
                        WHERE inspection_id = %(inspection_id)s
                        RETURNING *;
                    """
                else:
                    # 2b. INSERT new entry
                    insert_columns = ["claim_id"] + fields_to_update
                    if inspection_id:
                        insert_columns.append("inspection_id")

                    if "user_name" in data:
                        insert_columns.append("user_name")
                        params["user_name"] = data["user_name"]

                    values_placeholders = ", ".join(f"%({col})s" for col in insert_columns)
                    query = f"""
                        INSERT INTO pre_inspection_forms ({', '.join(insert_columns)})
                        VALUES ({values_placeholders})
                        RETURNING *;
                    """

                cur.execute(query, params)
                row = cur.fetchone()
                if not row:
                    self.conn.commit()
                    return None

                self.conn.commit()
                if changed_fields:
                    self.insert_claim_change(claim_id, user_name, current_date, f"Hire Vehicle Form {inspection_id}", changed_fields)

                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))

        except Exception as e:
            print(f"Error in upsert_pre_inspection_form: {e}")
            self.conn.rollback()
            return None

    def upsert_cancellation_form(self, claim_id: str, data: dict) -> dict | None:
        updatable_columns = [
            "name", "address", "postcode", "email",
            "cancellation_date", "cancellation_signature",
            "vehicle_reg"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]
        if not fields_to_update:
            return None

        # Extract vehicle_reg for per-car lookup (NULL = claim-level)
        vehicle_reg = data.get("vehicle_reg")

        changed_fields = []
        user_name = data.get("user_name", "Unknown")
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with self.conn.cursor() as cur:
                # 1. Check if entry already exists (per-car or claim-level)
                if vehicle_reg:
                    cur.execute(
                        "SELECT * FROM cancellation_forms WHERE claim_id = %(claim_id)s AND vehicle_reg = %(vehicle_reg)s",
                        {"claim_id": claim_id, "vehicle_reg": vehicle_reg}
                    )
                else:
                    cur.execute(
                        "SELECT * FROM cancellation_forms WHERE claim_id = %(claim_id)s AND vehicle_reg IS NULL",
                        {"claim_id": claim_id}
                    )
                old_row = cur.fetchone()
                record_exists = old_row is not None

                if record_exists:
                    columns = [desc[0] for desc in cur.description]
                    old_dict = dict(zip(columns, old_row))
                    
                    for col in fields_to_update:
                        old_val = old_dict.get(col)
                        new_val = data[col]
                        
                        if isinstance(old_val, (date, Decimal)):
                            old_val = str(old_val)
                        
                        comp_old = None if old_val == "" else old_val
                        comp_new = None if new_val == "" else new_val
                        
                        if comp_old != comp_new:
                            changed_fields.append(col)
                else:
                    changed_fields = [col for col in fields_to_update if data.get(col) is not None and data.get(col) != "" and data.get(col) != 'No' and data.get(col) != [] and data.get(col) != False]

                params = {"claim_id": claim_id, **{k: data[k] for k in fields_to_update}}
                if vehicle_reg:
                    params["vehicle_reg"] = vehicle_reg

                if record_exists:
                    # 2a. UPDATE existing entry
                    if not changed_fields:
                        return old_dict
                    set_clause = ", ".join(f"{col} = %({col})s" for col in fields_to_update)
                    if vehicle_reg:
                        where_clause = "claim_id = %(claim_id)s AND vehicle_reg = %(vehicle_reg)s"
                    else:
                        where_clause = "claim_id = %(claim_id)s AND vehicle_reg IS NULL"
                    query = f"""
                        UPDATE cancellation_forms 
                        SET {set_clause}
                        WHERE {where_clause}
                        RETURNING *;
                    """
                else:
                    # 2b. INSERT new entry
                    insert_columns = ["claim_id"] + fields_to_update
                    if "user_name" in data:
                        insert_columns.append("user_name")
                        params["user_name"] = data["user_name"]

                    values_placeholders = ", ".join(f"%({col})s" for col in insert_columns)
                    query = f"""
                        INSERT INTO cancellation_forms ({', '.join(insert_columns)})
                        VALUES ({values_placeholders})
                        RETURNING *;
                    """

                cur.execute(query, params)
                row = cur.fetchone()
                if row:
                    self.conn.commit()
                    if changed_fields:
                        self.insert_claim_change(claim_id, user_name, current_date, "Cancellation Form", changed_fields)
                        
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
            return None
        except Exception as e:
            print(f"Error in upsert_cancellation_form: {e}")
            self.conn.rollback()
            return None

    def upsert_storage_form(self, claim_id: str, data: dict) -> dict | None:
        updatable_columns = [
            "name", "postcode", "address1", "address2",
            "vehicle_make", "vehicle_model", "registration_number",
            "date_of_recovery", "storage_start_date", "storage_end_date",
            "number_of_days", "charges_per_day", "total_storage_charge",
            "recovery_charge", "subtotal", "vat_amount", "invoice_total",
            "client_date", "owner_date", "client_signature", "owner_signature" , "storage_location_key"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]
        if not fields_to_update:
            print("No fields to update in storage form")
            return None

        # Convert empty strings to None for DB writing
        cleaned_data = {k: None if v == "" else v for k, v in data.items()}
        
        changed_fields = []
        user_name = data.get("user_name", "Unknown")
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with self.conn.cursor() as cur:
                # 1. Check if entry already exists
                cur.execute("SELECT * FROM storage_forms WHERE claim_id = %(claim_id)s", {"claim_id": claim_id})
                old_row = cur.fetchone()
                record_exists = old_row is not None

                if record_exists:
                    columns = [desc[0] for desc in cur.description]
                    old_dict = dict(zip(columns, old_row))
                    
                    for col in fields_to_update:
                        old_val = old_dict.get(col)
                        # We use cleaned_data here because it already normalizes "" to None
                        new_val = cleaned_data[col]
                        
                        if isinstance(old_val, (date, Decimal)):
                            old_val = str(old_val)
                        comp_old = None if old_val == "" else old_val
                        comp_new = None if new_val == "" else new_val
                        
                        if comp_old != comp_new:
                            print(f"[CHANGE DETECTED] Field: '{col}' | Old: {repr(old_val)} -> New: {repr(new_val)}")
                            changed_fields.append(col)
                        else:
                            print(f"[NO CHANGE]       Field: '{col}' | Old: {repr(old_val)} -> New: {repr(new_val)}")
                else:
                    changed_fields = [col for col in fields_to_update if data.get(col) is not None and data.get(col) != "" and data.get(col) != 'No' and data.get(col) != [] and data.get(col) != False]

                params = {"claim_id": claim_id, **{k: cleaned_data[k] for k in fields_to_update}}

                if record_exists:
                    # 2a. UPDATE existing entry
                    if not changed_fields:
                        return old_dict
                    set_clause = ", ".join(f"{col} = %({col})s" for col in fields_to_update)
                    query = f"""
                        UPDATE storage_forms 
                        SET {set_clause}
                        WHERE claim_id = %(claim_id)s
                        RETURNING *;
                    """
                else:
                    # 2b. INSERT new entry
                    insert_columns = ["claim_id"] + fields_to_update
                    if "user_name" in data:
                        insert_columns.append("user_name")
                        params["user_name"] = cleaned_data.get("user_name", data["user_name"])

                    values_placeholders = ", ".join(f"%({col})s" for col in insert_columns)
                    query = f"""
                        INSERT INTO storage_forms ({', '.join(insert_columns)})
                        VALUES ({values_placeholders})
                        RETURNING *;
                    """

                cur.execute(query, params)
                row = cur.fetchone()
                if row:
                    self.conn.commit()
                    if changed_fields:
                        self.insert_claim_change(claim_id, user_name, current_date, "Storage Form", changed_fields)
                        
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
            return None
        except Exception as e:
            print(f"Error in upsert_storage_form: {e}")
            self.conn.rollback()
            return None



    def insert_claim(
            self,
            claimant_name: str | None,
            claim_type: str | None,
            council: str | None,
            claim_id: str | None = None
            ) -> bool:
            
            # If claim_id is provided, use it; otherwise let DB auto-generate
            if claim_id is not None:
                query = """
                    INSERT INTO claims (claim_id, claimant_name, claim_type, council)
                    VALUES (%s, %s, %s, %s)
                    RETURNING claim_id;
                """
                params = (claim_id, claimant_name, claim_type, council)
            else:
                # Let database auto-generate the ID
                query = """
                    INSERT INTO claims (claimant_name, claim_type, council)
                    VALUES (%s, %s, %s)
                    RETURNING claim_id;
                """
                params = (claimant_name, claim_type, council)
            
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                generated_id = cur.fetchone()[0]  # Get the auto-generated ID
                self.insert_invoice(generated_id)  # Use the generated ID
                self.conn.commit()
            return True

    def delete_claim(self, claim_id: str) -> bool:
        query = """
            DELETE FROM claims
            WHERE claim_id = %s;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                if cur.rowcount == 0:
                    return False
                self.conn.commit()
            return True
        except Exception as e:
            print(f"Error in delete_claim: {e}")
            self.conn.rollback()
            return False
        
    
    def update_claim_dynamic(self, claim_id: str, update_data: Dict[str, Any], updated_by: str = None) -> bool:
        fields = []
        values = []

        for field, value in update_data.items():
            fields.append(f"{field} = %s")
            values.append(value)  # psycopg2 automatically converts None -> NULL

        if not fields:
            return False

        query = f"""
            UPDATE claims
            SET {', '.join(fields)}
            WHERE claim_id = %s;
        """
        values.append(claim_id)

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, tuple(values))
                
                if cur.rowcount > 0:
                    self.conn.commit()
                    
                    # Log the changes if an updated_by user was provided
                    if updated_by:
                        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        updated_fields = list(update_data.keys())  # The fields updated are the keys in update_data
                        
                        self.insert_claim_change(
                            claim_id=claim_id,
                            user_name=updated_by,
                            date=current_date,
                            form="Claim Dashboard",
                            fields=updated_fields
                        )
                    return True
                
                return False
        except Exception as e:
            self.conn.rollback()
            print(f"Error updating claim dynamic: {e}")
            raise


    def upsert_rental_agreement(self, claim_id: str, data: dict, rental_agreement_id: str = None) -> dict | None:
        """
        Create or update rental agreement with support for multiple agreements per claim_id.
        
        Args:
            claim_id: The claim ID
            data: Dictionary of fields to update
            rental_agreement_id: Optional - if provided, updates specific agreement,
                                if not provided, creates a new one
        
        Returns:
            dict: The saved rental agreement record
        """
        
        def get_existing_rental(agreement_id: str = None):
            if agreement_id:
                query = """
                    SELECT
                        rental_agreement_id,
                        hire_vehicle_reg,
                        hire_vehicle_date_out,
                        hire_vehicle_date_in,
                        change_vehicle_history
                    FROM rental_agreements
                    WHERE rental_agreement_id = %s;
                """
                params = (agreement_id,)
            else:
                # Get the latest agreement for this claim_id (optional - you might want different logic)
                query = """
                    SELECT
                        rental_agreement_id,
                        hire_vehicle_reg,
                        hire_vehicle_date_out,
                        hire_vehicle_date_in,
                        change_vehicle_history
                    FROM rental_agreements
                    WHERE claim_id = %s
                    ORDER BY rental_agreement_id DESC
                    LIMIT 1;
                """
                params = (claim_id,)
            
            print(f"[DEBUG] Fetching existing rental for claim_id={claim_id}, agreement_id={agreement_id}")

            with self.conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()

                if not row:
                    print("[DEBUG] No existing rental found")
                    return {}

                cols = [d[0] for d in cur.description]
                result = dict(zip(cols, row))

                print(f"[DEBUG] Raw DB result: {result}")

                if result.get("change_vehicle_history") and isinstance(result["change_vehicle_history"], str):
                    try:
                        result["change_vehicle_history"] = json.loads(result["change_vehicle_history"])
                        print("[DEBUG] Parsed change_vehicle_history JSON successfully")
                    except Exception as e:
                        print(f"[ERROR] Failed to parse change_vehicle_history: {e}")
                        result["change_vehicle_history"] = []

                return result

        def handle_fleet_history(
            reg,
            old_out,
            old_in,
            new_out,
            new_in,
            miles_out_val,
            miles_in_val,
        ):
            print("\n" + "=" * 80)
            print("handle_fleet_history()")
            print("=" * 80)
            print(f"reg            : {reg}")
            print(f"claim_id       : {claim_id}")
            print(f"old_out        : {old_out}")
            print(f"old_in         : {old_in}")
            print(f"new_out        : {new_out}")
            print(f"new_in         : {new_in}")
            print(f"miles_out_val  : {miles_out_val}")
            print(f"miles_in_val   : {miles_in_val}")

            # invalid case
            if new_in and not new_out:
                print("EXIT -> Invalid state: hire_end exists but hire_start is missing")
                return

            # CASE 1
            if not old_out and not old_in:
                print("CASE 1 -> No existing fleet history")

                if new_out and not new_in:
                    print("ACTION -> insert_fleet_history (open hire)")
                    self.insert_fleet_history(
                        new_out,
                        None,
                        claim_id,
                        reg,
                        miles_in_val,
                        miles_out_val,
                    )
                elif new_out and new_in:
                    print("ACTION -> insert_fleet_history (closed hire)")
                    self.insert_fleet_history(
                        new_out,
                        new_in,
                        claim_id,
                        reg,
                        miles_in_val,
                        miles_out_val,
                    )
                else:
                    print("Nothing to insert")

            # CASE 2
            elif old_out and not old_in:
                print("CASE 2 -> Existing open hire")

                # Update if hire start changed OR hire end is now provided
                if new_out and (new_out != old_out or new_in):
                    print("ACTION -> update_fleet_history")

                    self.update_fleet_history(
                        old_hire_start=old_out,
                        new_hire_start=new_out,
                        hire_end=new_in,
                        claim_id=claim_id,
                        car_reg=reg,
                        miles_in=miles_in_val,
                        miles_out=miles_out_val,
                    )
                else:
                    print("No update required")
            # CASE 3
            elif old_out and old_in:
                print("CASE 3 -> Existing completed hire")

                self.update_fleet_history(
                    old_hire_start=old_out,
                    new_hire_start=new_out,
                    hire_end=new_in,
                    claim_id=claim_id,
                    car_reg=reg,
                    miles_in=miles_in_val,
                    miles_out=miles_out_val,
                )
            else:
                print("Reached unexpected state")

            # Automatically update car's current_miles from the latest hire miles
            latest_val = miles_in_val if (miles_in_val is not None and str(miles_in_val).strip() != "") else miles_out_val
            if reg and latest_val is not None and str(latest_val).strip() != "":
                try:
                    num_val = int(float(str(latest_val).strip()))
                    with self.conn.cursor() as cur:
                        cur.execute("UPDATE cars SET current_miles = %s WHERE UPPER(TRIM(reg_no)) = UPPER(TRIM(%s))", (num_val, reg))
                    self.conn.commit()
                    print(f"[AUTO-MILES] Updated car {reg} current_miles to {num_val}")
                except Exception as ex:
                    print(f"[AUTO-MILES] Error updating current_miles for {reg}: {ex}")

            print("handle_fleet_history() COMPLETE")
            print("=" * 80)

        def recalculate_car_availability(reg_no: str):
            if not reg_no:
                return

            query = """
                SELECT 1
                FROM rental_agreements r
                WHERE (
                    -- 1. NATIVE COLUMNS: Only check for IS NOT NULL and IS NULL
                    r.hire_vehicle_reg = %s 
                    AND r.hire_vehicle_date_out IS NOT NULL 
                    AND r.hire_vehicle_date_in IS NULL
                )
                OR EXISTS (
                    -- 2. JSON COLUMNS: Check for NULL, empty strings '', and "null" strings
                    SELECT 1
                    FROM jsonb_array_elements(r.change_vehicle_history) AS ch
                    WHERE ch->>'vehicle_reg' = %s
                    AND ch->>'date_out' IS NOT NULL 
                    AND ch->>'date_out' != ''
                    AND (ch->>'date_in' IS NULL OR ch->>'date_in' = '' OR ch->>'date_in' = 'null')
                )
                LIMIT 1;
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (reg_no, reg_no))
                is_currently_hired = cur.fetchone() is not None

            # If it is currently hired out, it's NOT available.
            is_available = not is_currently_hired
            self.update_is_available(reg_no, is_available)
            print(f"[DEBUG] Recalculated availability for {reg_no}: {is_available}")
        
        # ---------------------------
        # START MAIN EXECUTION
        # ---------------------------

        existing = get_existing_rental(rental_agreement_id)
        print(f"[DEBUG] Existing rental data: {existing}")

        # --- OLD REGS ---
        old_regs = set()

        if existing.get("hire_vehicle_reg"):
            old_regs.add(existing["hire_vehicle_reg"])

        old_history = existing.get("change_vehicle_history", []) or []
        for ch in old_history:
            reg = ch.get("vehicle_reg")
            if reg:
                old_regs.add(reg)

        print(f"[DEBUG] Old vehicle regs: {old_regs}")

        # --- NEW REGS ---
        new_regs = set()

        hire_reg = data.get("hire_vehicle_reg") or data.get("hire_vechicle_reg")
        if hire_reg:
            new_regs.add(hire_reg)

        change_history = data.get("change_vehicle_history", [])

        if isinstance(change_history, str):
            try:
                change_history = json.loads(change_history)
                print("[DEBUG] Parsed incoming change_vehicle_history JSON")
            except Exception as e:
                print(f"[ERROR] Failed to parse incoming change_vehicle_history: {e}")
                change_history = []

        # ==========================================
        # ADD IDS TO CHANGE VEHICLE HISTORY
        # ==========================================

        existing_history = existing.get("change_vehicle_history", []) or []

        existing_ids = [
            item.get("id")
            for item in existing_history
            if item.get("id") is not None
        ]

        next_id = max(existing_ids, default=0) + 1

        for item in change_history:
            if not item.get("id"):
                item["id"] = next_id
                next_id += 1

        print("[DEBUG] change_vehicle_history after ID assignment")
        print(change_history)

        for ch in change_history:
            reg = ch.get("vehicle_reg")
            if reg:
                new_regs.add(reg)

        print(f"[DEBUG] New vehicle regs: {new_regs}")

        # --- ONLY CHECK NEWLY INTRODUCED REGS ---
        regs_to_check = new_regs - old_regs
        print(f"[DEBUG] Regs to check (new - old): {regs_to_check}")

        for reg in regs_to_check:
            print(f"[DEBUG] Checking availability for vehicle: {reg}")

            status = self.check_is_available(reg)
            print(f"[DEBUG] Availability result: {status}")

            if not status["exists"]:
                print(f"[ERROR] Vehicle {reg} does not exist")
                raise ValueError(f"Vehicle {reg} does not exist")

            # if not status["is_available"]:
            #     print(f"[ERROR] Vehicle {reg} is occupied by claim_id {status['claim_id']}")
            #     raise ValueError(
            #         f"Vehicle {reg} is already occupied by claim_id {status['claim_id']}"
            #     )

        # --- PREPARE DATA FOR DB ---
        updatable_columns = [
            "hirer_name", "title", "permanent_address",
            "additional_driver_name", "licence_no",
            "new_date_issued", "new_expiry_date", "new_dob", "new_date_test_passed", "new_occupation", "new_licence_no",
            "date_issued", "expiry_date", "dob", "date_test_passed", "occupation",
            "daily_rate", "policy_excess", "deposit", "refuelling_charge",
            "insurance_company", "policy_no", "insurance_dates",
            "own_insurance_confirm", "insurance_date", "insurance_time",
            "motoring_offence_3yrs", "disqualified_5yrs", "accident_3yrs",
            "insurance_declined_5yrs", "dishonesty_conviction",
            "medical_condition1", "medical_condition2", "medical_details",
            "additional_driver_auth",
            "hire_vehicle_reg", "hire_vehicle_make", "hire_vehicle_model", "hire_vehicle_group",
            "hire_vehicle_date_out", "hire_vehicle_date_in",
            "hire_vehicle_fuel_out", "hire_vehicle_fuel_in", "hire_vehicle_rate_per_day",
            "change_vehicle_reg", "change_vehicle_make", "change_vehicle_model", "change_vehicle_group",
            "change_vehicle_date_out", "change_vehicle_date_in",
            "change_vehicle_fuel_out", "change_vehicle_fuel_in",
            "admin_fee", "delivery_charge", "cdw_per_day",
            "days_out", "days_in", "total_days",
            "rate_per_day", "refuelling_total",
            "subtotal", "vat", "total_cost",
            "declaration_date", "liability_date",
            "hirer_signature_terms", "company_signature",
            "hirer_signature_insurance", "declaration_signature", "liability_signature",
            "change_vehicle_history", "hire_vehicle_miles_out", "hire_vehicle_miles_in","valid_from", "valid_till"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]
        if not fields_to_update and not rental_agreement_id:
            # If creating new with no data fields, return None
            return None

        changed_fields = []
        user_name = data.get("user_name", "Unknown")
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Prepare parameters for the dynamically built query
        params = {"claim_id": claim_id}
        for k in fields_to_update:
            if k == "change_vehicle_history" and k in data:
                params[k] = json.dumps(data[k])
            else:
                params[k] = data[k]

        try:
            with self.conn.cursor() as cur:
                # 1. Check if entry already exists and get old values for comparison
                if rental_agreement_id:
                    # Update specific agreement by ID
                    cur.execute(
                        "SELECT * FROM rental_agreements WHERE rental_agreement_id = %s", 
                        (rental_agreement_id,)
                    )
                else:
                    # Check if there's already an agreement for this claim_id (optional - you might want to allow multiple)
                    cur.execute(
                        "SELECT * FROM rental_agreements WHERE claim_id = %s ORDER BY rental_agreement_id DESC LIMIT 1", 
                        (claim_id,)
                    )
                
                old_row = cur.fetchone()
                record_exists = old_row is not None

                if record_exists:
                    columns = [desc[0] for desc in cur.description]
                    old_dict = dict(zip(columns, old_row))
                    
                    # Check if we're updating the same record or need to create a new one
                    if rental_agreement_id and old_dict.get("claim_id") != claim_id:
                        # If rental_agreement_id belongs to a different claim_id, we should create a new record
                        record_exists = False
                        old_dict = {}
                    else:
                        for col in fields_to_update:
                            old_val = old_dict.get(col)
                            new_val = data[col]
                            
                            # Special handling for JSON field comparison
                            if col == "change_vehicle_history":
                                if isinstance(old_val, str):
                                    try:
                                        old_val = json.loads(old_val)
                                    except Exception:
                                        pass
                                
                                # Remove 'fromApi' from old_val to avoid false comparison
                                if isinstance(old_val, list):
                                    for item in old_val:
                                        if isinstance(item, dict):
                                            item.pop("fromApi", None)
                                            
                                # Remove 'fromApi' from new_val to avoid false comparison
                                if isinstance(new_val, list):
                                    for item in new_val:
                                        if isinstance(item, dict):
                                            item.pop("fromApi", None)

                            if isinstance(old_val, (date, Decimal)):
                                old_val = str(old_val)
                            
                            # Normalize empty strings to None for comparison to avoid false positives
                            comp_old = None if old_val == "" else old_val
                            comp_new = None if new_val == "" else new_val
                            
                            if comp_old != comp_new:
                                print(f"[DEBUG] CHANGE detected in '{col}': OLD = {comp_old}, NEW = {comp_new}")
                                changed_fields.append(col)
                            else:
                                print(f"[DEBUG] NO CHANGE in '{col}': value remains {comp_old}")
                else:
                    changed_fields = [col for col in fields_to_update if data.get(col) is not None and data.get(col) != "" and data.get(col) != 'No' and data.get(col) != [] and data.get(col) != False]

                # Build the query based on whether we're updating or inserting
                if record_exists and rental_agreement_id:
                    # 2a. UPDATE existing entry by rental_agreement_id
                    set_clause = ", ".join(f"{col} = %({col})s" for col in fields_to_update)
                    query = f"""
                        UPDATE rental_agreements 
                        SET {set_clause}
                        WHERE rental_agreement_id = %(rental_agreement_id)s
                        RETURNING *;
                    """
                    params["rental_agreement_id"] = rental_agreement_id
                else:
                    # 2b. INSERT new entry
                    insert_columns = ["claim_id"] + fields_to_update
                    if "user_name" in data:
                        insert_columns.append("user_name")
                        params["user_name"] = data["user_name"]

                    values_placeholders = ", ".join(f"%({col})s" for col in insert_columns)
                    query = f"""
                        INSERT INTO rental_agreements ({', '.join(insert_columns)})
                        VALUES ({values_placeholders})
                        RETURNING *;
                    """

                cur.execute(query, params)
                row = cur.fetchone()

                if not row:
                    return None

                # Log changes history if anything was updated or inserted
                if changed_fields:
                    self.insert_claim_change(claim_id, user_name, current_date, f"Rental Agreement", changed_fields)

                col_names = [desc[0] for desc in cur.description]
                result = dict(zip(col_names, row))

                # ---------------------------
                # 🚗 HIRE VEHICLE HISTORY
                # ---------------------------
                old_out = existing.get("hire_vehicle_date_out")
                old_in = existing.get("hire_vehicle_date_in")

                new_out = result.get("hire_vehicle_date_out")
                new_in = result.get("hire_vehicle_date_in")
                reg = result.get("hire_vehicle_reg")
                
                # Fetch miles out and in from the result
                miles_out_val = result.get("hire_vehicle_miles_out")
                miles_in_val = result.get("hire_vehicle_miles_in")

                if reg:
                    handle_fleet_history(reg, old_out, old_in, new_out, new_in, miles_out_val, miles_in_val)
                
                # ---------------------------
                # 🔁 CHANGE VEHICLE HISTORY
                # ---------------------------
                new_history = result.get("change_vehicle_history")

                if isinstance(new_history, str):
                    new_history = json.loads(new_history)
                new_history = new_history or []

                old_map = {
                    c.get("id"): c
                    for c in old_history
                    if c.get("id")
                }

                for change in new_history:
                    change_id = change.get("id")
                    change_reg = change.get("vehicle_reg")

                    if not change_reg:
                        continue

                    # Find old history using ID
                    old = old_map.get(change_id, {})

                    change_old_out = old.get("date_out")
                    change_old_in = old.get("date_in")

                    change_new_out = change.get("date_out")
                    change_new_in = change.get("date_in")

                    miles_in = change.get("miles_in")
                    miles_out = change.get("miles_out")

                    print("\nCHANGE VEHICLE MATCH")
                    print(f"id        : {change_id}")
                    print(f"old_out   : {change_old_out}")
                    print(f"old_in    : {change_old_in}")
                    print(f"new_out   : {change_new_out}")
                    print(f"new_in    : {change_new_in}")

                    handle_fleet_history(
                        change_reg,
                        change_old_out,
                        change_old_in,
                        change_new_out,
                        change_new_in,
                        miles_out,
                        miles_in
                    )

                # ---------------------------
                # 🚗 NEW AVAILABILITY LOGIC 
                # ---------------------------
                # Combine both old regs (in case a car was removed/changed) and new regs
                all_regs_to_recalculate = old_regs.union(new_regs)
                
                for r in all_regs_to_recalculate:
                    # Dynamically check true state across the DB for each affected car
                    recalculate_car_availability(r)

                # ---------------------------
                # 📊 CLAIM STATUS LOGIC
                # ---------------------------
                # Combine hire vehicle info and change history into a single list to find the latest
                hire_out = result.get("hire_vehicle_date_out")
                hire_in = result.get("hire_vehicle_date_in")
                hire_reg = result.get("hire_vehicle_reg")

                all_entries = []

                if hire_out or hire_in:
                    all_entries.append({
                        "vehicle_reg": hire_reg,
                        "date_out": parse_date(hire_out) if hire_out else None, 
                        "date_in": parse_date(hire_in) if hire_in else None
                    })

                for change in new_history:
                    change_reg = change.get("vehicle_reg")
                    out_date = parse_date(change.get("date_out"))
                    in_date = parse_date(change.get("date_in"))
                    if change_reg and (out_date or in_date):
                        all_entries.append({
                            "vehicle_reg": change_reg,
                            "date_out": out_date,
                            "date_in": in_date
                        })

                latest_entry = max(
                    (e for e in all_entries if e.get("date_out")),
                    key=lambda x: x["date_out"],
                    default=None
                )

                # Update claim status based on latest entry
                if latest_entry:
                    if latest_entry.get("date_out") and not latest_entry.get("date_in"):
                        self.update_claim_status(claim_id, "hire start")
                    elif latest_entry.get("date_out") and latest_entry.get("date_in"):
                        self.update_claim_status(claim_id, "hire end")

                self.conn.commit()
                return result

        except Exception as e:
            print(f"Error in upsert_rental_agreement: {e}")
            self.conn.rollback()
            return None

        
    def check_is_available(self, vehicle_reg: str):
        query = """
            SELECT 
                c.is_available,
                ra.claim_id AS current_holder_claim_id
            FROM cars c
            LEFT JOIN LATERAL (
                SELECT r.claim_id
                FROM rental_agreements r
                WHERE (
                    r.hire_vehicle_reg = c.reg_no 
                    AND r.hire_vehicle_date_out IS NOT NULL 
                    AND r.hire_vehicle_date_in IS NULL
                )
                OR EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(r.change_vehicle_history) AS ch
                    WHERE ch->>'vehicle_reg' = c.reg_no
                    AND ch->>'date_out' IS NOT NULL
                    AND (ch->>'date_in' = '' OR ch->>'date_in' IS NULL)
                )
                ORDER BY r.rental_agreement_id ASC
                LIMIT 1
            ) ra ON TRUE
            WHERE c.reg_no = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (vehicle_reg,))
            row = cur.fetchone()

            if not row:
                return {
                    "exists": False,
                    "is_available": False,
                    "claim_id": None
                }

            is_available, claim_id = row
            return {
                "exists": True,
                "is_available": is_available,
                "claim_id": claim_id
            }
    def upsert_claim_documents(self, claim_id: str, documents: dict) -> None:
        query = """
        INSERT INTO claim_documents (claim_id, documents)
        VALUES (%s, %s)
        ON CONFLICT (claim_id)
        DO UPDATE
        SET documents = claim_documents.documents || EXCLUDED.documents;
        """

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id, json.dumps(documents)))
                self.conn.commit()
        except Exception as e:
            print(f"Error in upsert_claim_documents: {e}")
            self.conn.rollback()


    def delete_claim_document(self, claim_id: str, doc_name: str) -> bool:
        query = """
        UPDATE claim_documents
        SET documents = documents - %s
        WHERE claim_id = %s
        RETURNING claim_id;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (doc_name, claim_id))
                result = cur.fetchone()
                self.conn.commit()
                return bool(result)
        except Exception as e:
            print(f"Error in delete_claim_document: {e}")
            self.conn.rollback()
            return False

            

    def create_user(self, username: str, password: str, role: str) -> dict | None:
        query = """
            INSERT INTO users (username, password, role)
            VALUES (%s, %s, %s)
            RETURNING id, username, role;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (username, password, role))
                row = cur.fetchone()
                self.conn.commit()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
            return None
        except Exception as e:
            print(f"Error in create_user: {e}")
            self.conn.rollback()
            return None
        
    def delete_user(self, user_id: int) -> bool:
        query = """
            DELETE FROM users
            WHERE id = %s
            RETURNING id;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (user_id,))
                row = cur.fetchone()
                self.conn.commit()
                return row is not None
        except Exception as e:
            print(f"Error in delete_user: {e}")
            self.conn.rollback()
            return False

    def get_all_non_admin_users(self) -> list[dict]:
        query = """
            SELECT id, username, role
            FROM users
            WHERE role != 'admin'
            ORDER BY id ASC;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"Error in get_all_non_admin_users: {e}")
            return []
    # ────────────────────────────────────────────────
    #  Read-only methods  no need for try/except + rollback
    # ────────────────────────────────────────────────

    def get_accident_claim(self, claim_id: str) -> dict | None:
        query = "SELECT * FROM accident_claims WHERE claim_id = %s;"
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None

    def get_pre_inspection_form(self, claim_id: str) -> list[dict]:  # Changed to list
        """
        Get ALL pre-inspection forms by claim_id (multiple rows)
        """
        query = """
        SELECT * FROM pre_inspection_forms 
        WHERE claim_id = %s 
        ORDER BY inspection_id ASC;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            rows = cur.fetchall()
            if rows:
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in rows]
        return []

    def get_pre_inspection_form_by_inspection(self, inspection_id: str) -> dict | None:
        query = "SELECT * FROM pre_inspection_forms WHERE inspection_id = %s;"
        with self.conn.cursor() as cur:
            cur.execute(query, (inspection_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None
    def get_cancellation_form(self, claim_id: str, vehicle_reg: str = None) -> dict | None:
        """Get cancellation form. If vehicle_reg is provided, get per-car form.
        Falls back to claim-level form (vehicle_reg IS NULL) if per-car not found."""
        if vehicle_reg:
            # Try per-car form first
            query = "SELECT * FROM cancellation_forms WHERE claim_id = %s AND vehicle_reg = %s;"
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id, vehicle_reg))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
            # Fall back to claim-level form
            query = "SELECT * FROM cancellation_forms WHERE claim_id = %s AND vehicle_reg IS NULL;"
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
            return None
        else:
            # Original behavior: get claim-level form
            query = "SELECT * FROM cancellation_forms WHERE claim_id = %s AND vehicle_reg IS NULL;"
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
        return None

    def get_all_cancellation_forms(self, claim_id: str) -> list:
        """Get all cancellation forms for a claim (per-car + claim-level)."""
        query = "SELECT * FROM cancellation_forms WHERE claim_id = %s ORDER BY vehicle_reg NULLS LAST;"
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            rows = cur.fetchall()
            if rows:
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in rows]
        return []

    def get_storage_form(self, claim_id: str) -> dict | None:
        query = "SELECT * FROM storage_forms WHERE claim_id = %s;"
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None

    # ============================================
    def get_rental_agreements_by_claim(self, claim_id: str) -> list:
        """
        Get all rental agreements for a claim.
        Returns list of agreements with basic info.
        """
        query = """
            SELECT 
                rental_agreement_id,
                claim_id,
                valid_from,
                valid_till,
                hire_vehicle_reg,
                hirer_name,
                user_name,
                total_cost
            FROM rental_agreements
            WHERE claim_id = %s
            ORDER BY rental_agreement_id DESC;
        """
        
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            rows = cur.fetchall()
            
            if not rows:
                return []
            
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in rows]
            
            return results

    def get_rental_agreement(
    self,
    claim_id: str,
    rental_agreement_id: int
) -> dict | None:

        query = """
            SELECT *
            FROM rental_agreements
            WHERE claim_id = %s
            AND rental_agreement_id = %s;
        """

        with self.conn.cursor() as cur:
            cur.execute(
                query,
                (claim_id, rental_agreement_id)
            )

            row = cur.fetchone()

            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))

        return None

    
    def delete_rental_agreement(
    self,
    claim_id: str,
    rental_agreement_id: int
) -> bool:

        query = """
            DELETE FROM rental_agreements
            WHERE claim_id = %s
            AND rental_agreement_id = %s;
        """

        with self.conn.cursor() as cur:
            cur.execute(
                query,
                (claim_id, rental_agreement_id)
            )

            self.conn.commit()

            return cur.rowcount > 0


    def get_all_claims(self) -> list[dict]:
        query = """
        WITH rental_agreements_filtered AS (
            -- Get the oldest rental agreement for each claim (smallest rental_agreement_id)
            SELECT DISTINCT ON (claim_id)
                claim_id,
                rental_agreement_id,
                hire_vehicle_reg,
                hire_vehicle_date_out,
                hire_vehicle_date_in,
                change_vehicle_history,
                hire_vehicle_miles_out,
                hire_vehicle_miles_in
            FROM rental_agreements
            WHERE hire_vehicle_date_out IS NOT NULL  -- Only agreements that have actually started
            ORDER BY claim_id, rental_agreement_id ASC  -- ASC = oldest first
        )
        SELECT
            c.*,
            
            -- latest invoice
            i.id AS invoice_id,
            i.invoice_datetime,
            i.info,

            -- hire_end_date: there are 3 cases:
            -- 1. If hire_vehicle_date_in IS NULL => NULL
            -- 2. If ANY change_vehicle_history date_in is '' (empty string) => NULL
            -- 3. Otherwise, GREATEST of all available date_in values
            CASE
                WHEN ra.hire_vehicle_date_in IS NULL THEN NULL
                WHEN EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE j->>'date_in' = ''
                ) THEN NULL
                ELSE GREATEST(
                    ra.hire_vehicle_date_in,
                    (
                        SELECT MAX((NULLIF(j->>'date_in',''))::date)
                        FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                        WHERE NULLIF(j->>'date_in','') IS NOT NULL
                    )
                )
            END AS hire_end_date,

            -- hire_start_date: earliest of hire_vehicle_date_out and JSON date_out
            LEAST(
                ra.hire_vehicle_date_out,
                (
                    SELECT MIN((NULLIF(j->>'date_out',''))::date)
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE NULLIF(j->>'date_out','') IS NOT NULL
                )
            ) AS hire_start_date,

            -- latest vehicle reg: checks BOTH main hire vehicle AND change_vehicle_history
            (
                SELECT vehicle_reg
                FROM (
                    -- Main hire vehicle from rental_agreements
                    SELECT 
                        ra.hire_vehicle_reg AS vehicle_reg,
                        ra.hire_vehicle_date_out AS date_out
                    WHERE NULLIF(ra.hire_vehicle_reg, '') IS NOT NULL
                    AND ra.hire_vehicle_date_out IS NOT NULL

                    UNION ALL

                    -- All vehicles from change_vehicle_history JSON
                    SELECT 
                        j->>'vehicle_reg' AS vehicle_reg,
                        (NULLIF(j->>'date_out', ''))::date AS date_out
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE NULLIF(j->>'date_out', '') IS NOT NULL
                    AND NULLIF(j->>'vehicle_reg', '') IS NOT NULL

                ) AS all_vehicles
                ORDER BY date_out DESC
                LIMIT 1
            ) AS latest_vehicle_reg,

            -- Include rental agreement IDs for reference
            ra.rental_agreement_id AS rental_agreement_id,
            ra.hire_vehicle_reg AS hire_vehicle_reg,
            ra.hire_vehicle_date_out AS hire_vehicle_date_out,
            ra.hire_vehicle_date_in AS hire_vehicle_date_in

        FROM claims c

        LEFT JOIN (
            SELECT DISTINCT ON (claim_id)
                id,
                claim_id,
                invoice_datetime,
                info
            FROM invoice
            ORDER BY claim_id, invoice_datetime DESC
        ) i
        ON c.claim_id = i.claim_id

        LEFT JOIN rental_agreements_filtered ra
        ON c.claim_id = ra.claim_id

        WHERE c.recently_deleted = FALSE;
        """
        with self.conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in rows]


        
    def get_claim_by_id(self, claim_id: str) -> dict | None:
        query = """
        SELECT
            c.*,

            -- latest invoice
            i.id AS invoice_id,
            i.invoice_datetime,
            i.info,

            -- hire_end_date (from the smallest rental_agreement_id)
            CASE
                WHEN ra.hire_vehicle_date_in IS NULL THEN NULL
                WHEN EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE j->>'date_in' = ''
                ) THEN NULL
                ELSE GREATEST(
                    ra.hire_vehicle_date_in,
                    (
                        SELECT MAX((NULLIF(j->>'date_in',''))::date)
                        FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                        WHERE NULLIF(j->>'date_in','') IS NOT NULL
                    )
                )
            END AS hire_end_date,

            -- hire_start_date (from the smallest rental_agreement_id)
            LEAST(
                ra.hire_vehicle_date_out,
                (
                    SELECT MIN((NULLIF(j->>'date_out',''))::date)
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE NULLIF(j->>'date_out','') IS NOT NULL
                )
            ) AS hire_start_date,

            -- latest vehicle reg (from the smallest rental_agreement_id)
            (
                SELECT vehicle_reg
                FROM (
                    SELECT 
                        ra.hire_vehicle_reg AS vehicle_reg,
                        ra.hire_vehicle_date_out AS date_out
                    WHERE NULLIF(ra.hire_vehicle_reg, '') IS NOT NULL
                    AND ra.hire_vehicle_date_out IS NOT NULL

                    UNION ALL

                    SELECT
                        j->>'vehicle_reg' AS vehicle_reg,
                        (NULLIF(j->>'date_out',''))::date AS date_out
                    FROM jsonb_array_elements(ra.change_vehicle_history::jsonb) AS j
                    WHERE NULLIF(j->>'date_out','') IS NOT NULL
                    AND NULLIF(j->>'vehicle_reg','') IS NOT NULL

                ) AS all_vehicles
                ORDER BY date_out DESC
                LIMIT 1
            ) AS latest_vehicle_reg

        FROM claims c

        LEFT JOIN (
            SELECT DISTINCT ON (claim_id)
                id,
                claim_id,
                invoice_datetime,
                info
            FROM invoice
            ORDER BY claim_id, invoice_datetime DESC
        ) i
        ON c.claim_id = i.claim_id

        LEFT JOIN LATERAL (
            SELECT *
            FROM rental_agreements ra
            WHERE ra.claim_id = c.claim_id
            ORDER BY ra.rental_agreement_id ASC
            LIMIT 1
        ) ra ON TRUE

        WHERE c.claim_id = %s
        AND c.recently_deleted = FALSE;
        """

        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()

            if row:
                columns = [desc[0] for desc in cur.description]
                claim = dict(zip(columns, row))

            
                if claim.get("invoice_datetime"):
                    claim["status"] = "invoice sent"

                elif claim.get("hire_end_date"):
                    claim["status"] = "hire end"

                elif claim.get("pay_date"):
                    claim["status"] = "client paid"

                elif claim.get("hire_start_date"):
                    claim["status"] = "hire start"

                else:
                    claim["status"] = "claim created"

                return claim

        return None
    def get_claim_documents(self, claim_id: str) -> dict | None:
        query = "SELECT * FROM claim_documents WHERE claim_id = %s;"
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None

    def get_user_by_username(self, username: str) -> dict | None:
        query = "SELECT * FROM users WHERE username = %s;"
        with self.conn.cursor() as cur:
            cur.execute(query, (username,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None
    
    
   
   
    def soft_delete_claim(self, claim_id: str, deleted_by: str) -> bool:
        query = """
            UPDATE claims
            SET recently_deleted = TRUE,
                recently_deleted_date = NOW(),
                deleted_by = %s
            WHERE claim_id = %s;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (deleted_by, claim_id))
                if cur.rowcount == 0:
                    return False
                self.conn.commit()
            return True
        except Exception as e:
            print(f"Error in soft_delete_claim: {e}")
            self.conn.rollback()
            return False
        
    def restore_short_claim(self, claim_id: str) -> bool:
        print("hello")
        query = """
            UPDATE claims
            SET recently_deleted = FALSE,
                recently_deleted_date = NOW(),
                deleted_by = NULL
            WHERE claim_id = %s;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                print(f"restore_claim affected {cur.rowcount} rows")
                self.conn.commit()
            return True
        except Exception as e:
            print(f"Error in restore_claim: {e}")
            self.conn.rollback()
            return False
        
        
    def get_recently_deleted_claims(self) -> list[dict]:
        query = """
            SELECT *
            FROM claims
            WHERE recently_deleted = TRUE;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"Error fetching recently deleted claims: {e}")
            return []

            return {}
        
        
    def permanently_delete_recently_deleted_claims(self) -> int:
        query = """
            DELETE FROM claims
            WHERE recently_deleted = TRUE
            AND recently_deleted_date < NOW() - INTERVAL '3 days';
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query)
                deleted_count = cur.rowcount
                self.conn.commit()
                return deleted_count
        except Exception as e:
            print(f"Error deleting recently deleted claims: {e}")
            return 0
        
    def insert_invoice(
    self,
    claim_id: str,
    info: str = None,
    docs: list = None,
    storage_bill: float = None,
    rent_bill: float = None,
    user_name: str = None
) -> int:

        try:
            with self.conn.cursor() as cur:
                # Check if the invoice already exists
                cur.execute(
                    "SELECT id FROM invoice WHERE claim_id = %s;",
                    (claim_id,)
                )
                existing_invoice = cur.fetchone()
                print(existing_invoice)
                invoice_exists = existing_invoice is not None
                
                # If invoice already exists and Hire Agreement is not present,
                # do NOT update anything.
                if invoice_exists and (
                    not docs or
                    not any(doc.startswith("Hire Agreement") for doc in docs)
                ):
                    print(
                        f"Invoice already exists for claim_id {claim_id} and no Hire Agreement present. Skipping update."
                    )
                    return existing_invoice[0]

                # 1. Prepare data
                fields = {
                    "claim_id": claim_id,
                    "info": info,
                    "docs": docs,
                    "storage_bill": storage_bill,
                    "rent_bill": rent_bill,
                    "user_name": user_name,
                    # New invoice -> no datetime yet; existing invoice -> stamp now
                    "invoice_datetime": datetime.now() if invoice_exists else None
                }

                insert_fields = {k: v for k, v in fields.items() if v is not None}
                columns = ", ".join(insert_fields.keys())
                placeholders = ", ".join(["%s"] * len(insert_fields))

                update_fields = [
                    f"{k} = EXCLUDED.{k}"
                    for k in insert_fields.keys()
                    if k != "claim_id"
                ]

                if update_fields:
                    update_clause = ", ".join(update_fields)
                    conflict_clause = f"DO UPDATE SET {update_clause}"
                else:
                    # Nothing besides claim_id to update on conflict
                    conflict_clause = "DO NOTHING"

                upsert_query = f"""
                    INSERT INTO invoice ({columns})
                    VALUES ({placeholders})
                    ON CONFLICT (claim_id)
                    {conflict_clause}
                    RETURNING id;
                """

                cur.execute(upsert_query, tuple(insert_fields.values()))
                row = cur.fetchone()

                if row is None:
                    # Conflict occurred and DO NOTHING fired (no row returned) —
                    # fetch the existing id instead.
                    cur.execute(
                        "SELECT id FROM invoice WHERE claim_id = %s;",
                        (claim_id,)
                    )
                    row = cur.fetchone()

                invoice_id = row[0]
                # If any Hire Agreement document is present, update claim status
                if docs and any(doc.startswith("Hire Agreement") for doc in docs):
                    self.update_claim_status(claim_id, "invoice sent")

                # Log claim change only for updates
                if invoice_exists:
                    self.insert_claim_change(
                        claim_id=claim_id,
                        user_name=user_name,
                        date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        form="Invoice Sent",
                        fields=docs
                    )

                self.conn.commit()
                return invoice_id

        except Exception as e:
            print(f"Error inserting/updating invoice: {e}")
            self.conn.rollback()
            return 0

    def update_invoice(
    self,
    invoice_id: int,
    info=None,
    storage_bill=None,
    rent_bill=None,
    user_name=None,
    payment_date=None,
    payment_amount=None,
    status=None,
    user=None
):
        fields = []
        values = []

        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT payment_date, claim_id FROM invoice WHERE id = %s",
                    (invoice_id,)
                )
                prev = cur.fetchone()

                old_payment_date = prev[0] if prev else None
                claimId = prev[1] if prev else None

                if info is not None:
                    fields.append("info = %s")
                    values.append(info)

                if storage_bill is not None:
                    fields.append("storage_bill = %s")
                    values.append(storage_bill)

                if rent_bill is not None:
                    fields.append("rent_bill = %s")
                    values.append(rent_bill)

                if user_name is not None:
                    fields.append("user_name = %s")
                    values.append(user_name)

                if payment_date is not None:
                    fields.append("payment_date = %s")
                    values.append(payment_date)

                if payment_amount is not None:
                    fields.append("payment_amount = %s")
                    values.append(payment_amount)

                if status is not None:
                    fields.append("status = %s")
                    values.append(status)

                if not fields:
                    return 0

                query = f"""
                    UPDATE invoice
                    SET {", ".join(fields)}
                    WHERE id = %s
                    RETURNING id, payment_date;
                """

                values.append(invoice_id)

                cur.execute(query, values)
                result = cur.fetchone()

                if result is None:
                    return 0
                #TODO : right now this feature is removed because client wanted,
                # new_payment_date = result[1]
                # if old_payment_date is None and new_payment_date is not None:
                #     self.close_claim(claimId, user, 'Invoice payment recorded')

                self.conn.commit()
                return result[0]

        except Exception as e:
            print(f"Error updating invoice: {e}")
            self.conn.rollback()
            return 0    
        

    def update_invoice_datetime(self, invoice_id: int, invoice_datetime):
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE invoice
                    SET invoice_datetime = %s
                    WHERE id = %s
                    RETURNING id;
                    """,
                    (invoice_datetime, invoice_id)
                )

                result = cur.fetchone()

                if result is None:
                    self.conn.rollback()
                    return 0

                self.conn.commit()
                return result[0]

        except Exception as e:
            print(f"Error updating invoice datetime: {e}")
            self.conn.rollback()
            return 0


    def get_all_invoices(self):

        query = """
            SELECT
                i.id,
                i.claim_id,
                c.claimant_name,
                c.claim_type,
                i.invoice_datetime,
                i.info,
                i.docs,
                i.storage_bill,
                i.rent_bill,
                i.user_name,

                latest_offer.payment_received,
                latest_offer.payment_status,
                latest_offer.payment_received * 0.15 AS solicitor_fee,
                latest_offer.date_received,

                hire.hire_start_date,
                hire.hire_end_date,

                CASE
                    WHEN hire.hire_start_date IS NULL THEN NULL
                    ELSE GREATEST(
                        0,
                        (
                            COALESCE(
                                hire.hire_end_date,
                                CURRENT_DATE
                            )
                            - hire.hire_start_date
                        ) + 1
                    )
                END AS hire_days

            FROM invoice i

            LEFT JOIN claims c
                ON c.claim_id = i.claim_id

            LEFT JOIN LATERAL (
                SELECT *
                FROM rental_agreements ra
                WHERE ra.claim_id = i.claim_id
                ORDER BY ra.rental_agreement_id ASC
                LIMIT 1
            ) ra ON TRUE

            LEFT JOIN offer o
                ON o.claim_id = i.claim_id

            -- =====================================
            -- PARSE JSON ONLY ONCE
            -- =====================================
            LEFT JOIN LATERAL (
                SELECT
                    MIN(NULLIF(j->>'date_out', '')::date) AS min_date_out,
                    MAX(NULLIF(j->>'date_in', '')::date)  AS max_date_in,
                    BOOL_OR(NULLIF(j->>'date_out', '') IS NOT NULL) AS has_date_out,
                    BOOL_OR(NULLIF(j->>'date_in', '') IS NOT NULL)  AS has_date_in
                FROM jsonb_array_elements(
                    COALESCE(
                        ra.change_vehicle_history::jsonb,
                        '[]'::jsonb
                    )
                ) j
            ) hist ON TRUE

            -- =====================================
            -- HIRE CALCULATIONS
            -- =====================================
            LEFT JOIN LATERAL (
                SELECT
                    LEAST(
                        ra.hire_vehicle_date_out,
                        hist.min_date_out
                    ) AS hire_start_date,

                    CASE
                        WHEN ra.hire_vehicle_date_in IS NOT NULL
                            AND hist.has_date_out
                            AND NOT hist.has_date_in
                        THEN NULL
                        ELSE GREATEST(
                            ra.hire_vehicle_date_in,
                            hist.max_date_in
                        )
                    END AS hire_end_date
            ) hire ON TRUE

            -- =====================================
            -- OFFER CALCULATIONS (from offers JSONB array)
            -- Uses the latest offer by date where status = 'paid'
            -- =====================================
            LEFT JOIN LATERAL (
                SELECT
                    (elem->>'amount')::numeric AS payment_received,
                    (elem->>'status' = 'paid') AS payment_status,
                    elem->>'date' AS date_received
                FROM jsonb_array_elements(COALESCE(o.offers, '[]'::jsonb)) AS elem
                WHERE elem->>'status' = 'paid'
                  AND elem->>'date' IS NOT NULL
                  AND elem->>'date' != ''
                ORDER BY (elem->>'date') DESC
                LIMIT 1
            ) latest_offer ON TRUE

            WHERE c.recently_deleted = FALSE

            ORDER BY i.invoice_datetime DESC;
        """

        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return cur.fetchall()
        except Exception as e:
            print(f"Error fetching all invoices: {e}")
            return []
    def get_invoices_by_claim_id(self, claim_id: str):
        query = """
            SELECT id, claim_id, invoice_datetime, info,
            docs, storage_bill, rent_bill, user_name, payment_date, payment_amount
            FROM invoice
            WHERE claim_id = %s
            ORDER BY invoice_datetime DESC;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                rows = cur.fetchall()
                return rows
        except Exception as e:
            print(f"Error fetching invoices: {e}")
            return []
        

    def change_user_password(self, username: str, new_password: str) -> bool:
        query = """
            UPDATE users
            SET password = %s
            WHERE username = %s
            RETURNING id;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (new_password, username))
                row = cur.fetchone()
                self.conn.commit()
                return row is not None
        except Exception as e:
            print(f"Error in change_user_password: {e}")
            self.conn.rollback()
            return False
 
 
 
    def insert_car(self, model, name, reg_no, attributes=None) -> bool:
        try:
            query = """
                INSERT INTO cars (model, name, reg_no, attributes)
                VALUES (%s, %s, %s, %s)
            """
            if attributes is None:
                attributes = []
            with self.conn.cursor() as cur:
                cur.execute(query, (model, name, reg_no, attributes))
            self.conn.commit()
            return True
        except psycopg2.errors.UniqueViolation:
            self.conn.rollback()
            raise Exception("Car with this registration number already exists")
        except Exception as e:
            self.conn.rollback()
            raise e


    def update_car(self, car_id: int, data: dict) -> bool:
        if not data:
            return True

        allowed_columns = {
            "model", "name", "service_time", "attributes", "mot_date",
            "road_tax", "current_miles", "last_service_miles", "ownership",
            "ownership_amount", "last_miles_in"
        }

        fields_to_update = {k: v for k, v in data.items() if k in allowed_columns}
        if not fields_to_update:
            return True

        set_clauses = [f"{col} = %s" for col in fields_to_update.keys()]
        values = list(fields_to_update.values())
        values.append(car_id)

        try:
            query = f"""
                UPDATE cars
                SET {', '.join(set_clauses)}
                WHERE id = %s
            """

            with self.conn.cursor() as cur:
                cur.execute(query, tuple(values))
                updated = cur.rowcount

            self.conn.commit()
            return updated > 0

        except psycopg2.errors.UniqueViolation:
            self.conn.rollback()
            raise Exception("Car with this registration number already exists")

        except Exception as e:
            self.conn.rollback()
            raise e

    def get_car_by_id(self, car_id: int):
        query = "SELECT * FROM cars WHERE id=%s"
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (car_id,))
            return cur.fetchone()
        

    def get_all_cars(self):
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    c.id,
                    c.model,
                    c.name,
                    c.reg_no,
                    c.is_available,
                    c.is_long_hire,
                    c.service_time,
                    c.last_service_miles,
                    c.mot_date,
                    c.mot_doc,
                    c.road_tax,
                    c.ownership,
                    c.ownership_amount,
                    c.attributes,
                    
                    -- Automatically get miles from latest claim (by date out), falling back to c.current_miles
                    COALESCE(latest_miles.miles, c.current_miles) AS current_miles,
                    
                    -- Conditionally select current holder based on is_long_hire
                    CASE 
                        WHEN c.is_long_hire THEN cl.long_claim_id
                        ELSE ra.claim_id
                    END AS current_holder_claim_id
                    
                FROM cars c

                -- LATEST MILES: Get mileage from the claim with the most recent date out
                LEFT JOIN LATERAL (
                    SELECT miles
                    FROM (
                        SELECT 
                            fh.hire_start::date AS date_out,
                            fh.id AS sort_id,
                            COALESCE(
                                NULLIF(REPLACE(TRIM(fh.miles_in::text), ',', ''), '')::numeric::integer,
                                NULLIF(REPLACE(TRIM(fh.miles_out::text), ',', ''), '')::numeric::integer
                            ) AS miles
                        FROM fleet_history fh
                        WHERE UPPER(TRIM(fh.car_reg)) = UPPER(TRIM(c.reg_no))
                          AND (
                              NULLIF(TRIM(fh.miles_in::text), '') IS NOT NULL
                              OR NULLIF(TRIM(fh.miles_out::text), '') IS NOT NULL
                          )

                        UNION ALL

                        SELECT 
                            r.hire_vehicle_date_out::date AS date_out,
                            r.rental_agreement_id AS sort_id,
                            COALESCE(
                                NULLIF(REPLACE(TRIM(r.hire_vehicle_miles_in::text), ',', ''), '')::numeric::integer,
                                NULLIF(REPLACE(TRIM(r.hire_vehicle_miles_out::text), ',', ''), '')::numeric::integer
                            ) AS miles
                        FROM rental_agreements r
                        WHERE UPPER(TRIM(r.hire_vehicle_reg)) = UPPER(TRIM(c.reg_no))
                          AND r.hire_vehicle_date_out IS NOT NULL
                          AND (
                              NULLIF(TRIM(r.hire_vehicle_miles_in::text), '') IS NOT NULL
                              OR NULLIF(TRIM(r.hire_vehicle_miles_out::text), '') IS NOT NULL
                          )
                    ) combined_hires
                    WHERE miles IS NOT NULL
                    ORDER BY date_out DESC NULLS LAST, sort_id DESC
                    LIMIT 1
                ) latest_miles ON true

                -- NORMAL HIRE: Get the current holder from rental_agreements (smallest ID first)
                LEFT JOIN LATERAL (
                    SELECT r.claim_id
                    FROM rental_agreements r
                    WHERE (
                        r.hire_vehicle_reg = c.reg_no 
                        AND r.hire_vehicle_date_out IS NOT NULL 
                        AND r.hire_vehicle_date_in IS NULL
                    )
                    OR EXISTS (
                        SELECT 1
                        FROM jsonb_array_elements(r.change_vehicle_history) AS ch
                        WHERE ch->>'vehicle_reg' = c.reg_no
                        AND ch->>'date_out' IS NOT NULL
                        AND (ch->>'date_in' = '' OR ch->>'date_in' IS NULL)
                    )
                    ORDER BY r.rental_agreement_id ASC
                    LIMIT 1
                ) ra ON c.is_long_hire = false

                -- LONG HIRE: Get latest claimant record
                LEFT JOIN LATERAL (
                    SELECT clm.long_claim_id
                    FROM claimant clm
                    WHERE clm.car_id = c.id
                    ORDER BY clm.start_date DESC NULLS LAST, clm.id DESC
                    LIMIT 1
                ) cl ON c.is_long_hire = true

                ORDER BY c.id ASC
            """)

            return cur.fetchall()

    def get_free_cars(self):
        query = "SELECT * FROM cars WHERE is_long_hire = FALSE ORDER BY id ASC"
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
        

    def sync_last_service_miles(self, car_id: int):
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                UPDATE cars 
                SET last_service_miles = COALESCE(current_miles, 0)
                WHERE id = %s 
                RETURNING *
            """, (car_id,))
            updated_car = cur.fetchone()
            
            # Auto-resolve any active service_due alert for this car
            cur.execute("""
                UPDATE fleet_alerts
                SET status = 'resolved', resolved_at = CURRENT_TIMESTAMP
                WHERE car_id = %s AND alert_type = 'service_due' AND status = 'active'
            """, (car_id,))

            return updated_car    
    def get_non_long_hire_cars_count(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM cars
                WHERE is_long_hire = FALSE
            """)
            return cur.fetchone()[0]
        
        
    def get_available_cars(self):
        query = """
            SELECT *
            FROM cars
            WHERE is_long_hire = TRUE
            AND id NOT IN (
                SELECT car_id
                FROM claimant
                WHERE end_date IS NULL
            )
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
        
         # ---------------------- LONG CLAIMS ----------------------
    def insert_long_claim(self, starting_date, ending_date, hirer_name=None):
        try:
            query = """
                INSERT INTO long_claims (starting_date, ending_date, hirer_name)
                VALUES (%s, %s, %s)
                RETURNING id;
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (starting_date, ending_date, hirer_name))
                long_claim_id = cur.fetchone()[0]
                self.conn.commit()
                self.insert_long_hire_invoice(claim_id=long_claim_id, amount=0 , user_name=None )
            return long_claim_id
        except Exception as e:
            self.conn.rollback()
            raise e

    def update_long_claim(self, long_claim_id, starting_date, ending_date, hirer_name=None):
        try:
            query = """
                UPDATE long_claims
                SET starting_date = %s,
                    ending_date = %s,
                    hirer_name = %s
                WHERE id = %s;
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (starting_date, ending_date, hirer_name, long_claim_id))
                self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            raise e
    def add_car_to_long_claim(self, long_claim_id: str, car_id: int):
        try:
            query = "INSERT INTO long_claim_cars (long_claim_id, car_id) VALUES (%s, %s);"
            with self.conn.cursor() as cur:
                cur.execute(query, (long_claim_id, car_id))
                self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    def remove_car_from_long_claim(self, long_claim_id: str, car_id: int):
        try:
            query = "DELETE FROM long_claim_cars WHERE long_claim_id=%s AND car_id=%s;"
            with self.conn.cursor() as cur:
                cur.execute(query, (long_claim_id, car_id))
                self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    # ---------------------- CLAIMANT ----------------------
    def insert_claimant(
    self,
    long_claim_id,
    car_id,
    start_date=None,
    end_date=None,
    miles=None,
    name=None,
    location=None,
    delivery_charges=0,
    claimant_id=None,
    ref_no=None
):
        try:
            query = """
                INSERT INTO claimant
                (claimant_id, ref_no, long_claim_id, car_id, start_date, end_date, miles, name, location, delivery_charges)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """
            with self.conn.cursor() as cur:
                cur.execute(
                    query,
                    (
                        claimant_id,
                        ref_no,
                        long_claim_id,
                        car_id,
                        start_date,
                        end_date,
                        miles,
                        name,
                        location,
                        delivery_charges
                    )
                )
                new_id = cur.fetchone()[0]
            print(f"Inserted claimant with ID: {new_id}")
            self.conn.commit()
            return new_id

        except errors.UniqueViolation:
            print('hello')
            self.conn.rollback()
            raise HTTPException(
                status_code=400,
                detail="Claimant ID already exists"
            )

        except Exception as e:
            print('hwllo')
            self.conn.rollback()
            raise e
        
        
        

    def update_claimant(self, claimant_id: int, update_data: dict):
        try:
            if not update_data:
                return False

            fields = []
            values = []

            # Iterate over only the explicitly provided fields
            for key, value in update_data.items():
                fields.append(f"{key}=%s")
                values.append(value)  # If value is None, psycopg2 makes it NULL

            query = f"""
                UPDATE claimant
                SET {', '.join(fields)}
                WHERE id=%s
            """
            values.append(claimant_id)

            with self.conn.cursor() as cur:
                cur.execute(query, tuple(values))

            self.conn.commit()
            return True

        except errors.UniqueViolation:
            self.conn.rollback()
            raise HTTPException(
                status_code=400,
                detail="Claimant ID already exists"
            )

        except Exception as e:
            self.conn.rollback()
            raise e    


    def delete_claimant(self, claimant_id: int):
        try:
            query = "DELETE FROM claimant WHERE id=%s"
            with self.conn.cursor() as cur:
                cur.execute(query, (claimant_id,))
            self.conn.commit()
            return cur.rowcount > 0  # True if a row was deleted
        except Exception as e:
            self.conn.rollback()
            raise e
        
    def get_claimant(self, claimant_id=None, long_claim_id=None, car_id=None):
        query = "SELECT * FROM claimant WHERE 1=1"
        params = []

        if claimant_id:
            query += " AND id=%s"
            params.append(claimant_id)

        if long_claim_id:
            query += " AND long_claim_id=%s"
            params.append(long_claim_id)

        if car_id:
            query += " AND car_id=%s"
            params.append(car_id)

        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()

    def get_all_claimants(self):
        query = "SELECT * FROM claimant ORDER BY id DESC"
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
        
    def get_long_claims_for_refs(self, ref_nos: list):
        if not ref_nos:
            return []

        query = """
            SELECT 
                ref_no, 
                array_agg(DISTINCT long_claim_id) as long_claim_ids
            FROM claimant 
            WHERE ref_no = ANY(%s)
            GROUP BY ref_no
        """

        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (ref_nos,))
            return cur.fetchall()
        

    # ---------------------- HIRE CHECKLIST ----------------------
  

    def get_all_long_claims(self):
        query = """
            SELECT
                id,
                starting_date,
                ending_date,
                invoice_sent,
                date_sent,
                hirer_name
                
            FROM long_claims
            WHERE recently_deleted = FALSE
            ORDER BY id DESC
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
        


    def get_claimants_by_car(self, car_id,claim_id):
        query = """
            SELECT *
            FROM claimant
            WHERE car_id = %s AND long_claim_id = %s
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (car_id, claim_id))
            return cur.fetchall()

    def get_claimants_for_claim(self, long_claim_id: str):
        query = """
            SELECT *
            FROM claimant
            WHERE long_claim_id = %s
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (long_claim_id,))
            data = cur.fetchall()  # fetch results while cursor is still open
            return data
    def get_cars_by_long_claim(self, long_claim_id):
        query = """
            SELECT c.*
            FROM long_claim_cars lcc
            JOIN cars c ON c.id = lcc.car_id
            WHERE lcc.long_claim_id = %s
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (long_claim_id,))
            return cur.fetchall()

    def get_long_claim_by_id(self, claim_id):
        query = """
            SELECT
                id,
                starting_date,
                ending_date,
                invoice_sent,
                hirer_name
            FROM long_claims
            WHERE id = %s
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (claim_id,))
            return cur.fetchone()
        


    def mark_invoice(self, long_claim_id: str):
        try:
            query = """
                UPDATE long_claims
                SET invoice_sent = TRUE,
                    date_sent = CURRENT_DATE
                WHERE id = %s
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (long_claim_id,))
            self.conn.commit()
            return cur.rowcount > 0  # True if a row was updated
        except Exception as e:
            self.conn.rollback()
            raise e

    def mark_as_recently_deleted(self, claim_id: str, deleted_by: str):
        query = """
            UPDATE long_claims
            SET recently_deleted = TRUE,
                recently_deleted_date = NOW(),
                deleted_by = %s
            WHERE id = %s
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (deleted_by, claim_id))
            self.conn.commit()
            return cur.rowcount    
    def delete_long_claim(self, claim_id: str):
        query = "DELETE FROM long_claims WHERE id = %s"
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            self.conn.commit()
            return cur.rowcount > 0  # True if a row was deleted
        
    def restore_claim(self, claim_id: str):
        query = """
            UPDATE long_claims
            SET recently_deleted = FALSE,
                recently_deleted_date = NULL
            WHERE id = %s
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            self.conn.commit()
            return cur.rowcount
        

    def get_soft_deleted_long_claims(self):
        query = """
            SELECT
                id,
                starting_date,
                ending_date,
                invoice_sent,
                date_sent,
                hirer_name,
                deleted_by
            FROM long_claims
            WHERE recently_deleted = TRUE
            ORDER BY id DESC
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()


    def upsert_hire_checklist(
    self,
    long_claim_id: str,
    car_id: int,
    claimant_id: int,
    data: dict
) -> dict | None:

        updatable_columns = [
            "condition_1", "condition_2", "condition_3", "condition_4", "condition_5",
            "condition_6", "condition_7", "condition_8", "condition_9", "condition_10",
            "condition_11", "condition_12", "condition_13", "condition_14", "condition_15",
            "condition_16", "condition_17", "condition_18", "condition_19", "condition_20",
            "condition_21", "condition_22", "condition_23", "condition_24", "condition_25",
            "condition_26", "condition_27", "condition_28", "condition_29", "condition_30",
            "date", "customer", "detailer", "order_number",
            "year", "make", "model",
            "notes", "recommendations",
            "customer_signature", "detailer_signature",
            "base_vehicle_image", "annotated_vehicle_image"
        ]

        fields_to_update = [col for col in updatable_columns if col in data]


        try:
            with self.conn.cursor() as cur:

                columns = ["long_claim_id", "car_id", "claimant_id"] + fields_to_update
                values_placeholders = ", ".join(f"%({col})s" for col in columns)

                set_clause = ", ".join(f"{col} = EXCLUDED.{col}" for col in fields_to_update)

                query = f"""
                INSERT INTO hire_checklist ({', '.join(columns)})
                VALUES ({values_placeholders})
                ON CONFLICT (long_claim_id, car_id, claimant_id)
                DO UPDATE SET
                {set_clause}
                RETURNING *;
                """

                params = {
                    "long_claim_id": long_claim_id,
                    "car_id": car_id,
                    "claimant_id": claimant_id,
                    **{col: data[col] for col in fields_to_update}
                }

                cur.execute(query, params)
                row = cur.fetchone()

                if not row:
                    self.conn.commit()
                    return None

                columns_list = [desc[0] for desc in cur.description]
                self.conn.commit()

                return dict(zip(columns_list, row))

        except Exception as e:
            self.conn.rollback()
            print("Error in upsert_hire_checklist:", e)
            return None

    def get_hire_checklists(
    self,
    long_claim_id: str,
    car_id: int,
    claimant_id: int
) -> list[dict]:
        """
        Get ALL hire checklists matching the given long_claim_id + car_id + claimant_id.
        Returns list of dictionaries (each = one checklist row), ordered by inspection_id.
        Returns empty list if no records found.
        """
        query = """
        SELECT * FROM hire_checklist
        WHERE long_claim_id = %s
        AND car_id = %s
        AND claimant_id = %s
        ORDER BY inspection_id ASC;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (long_claim_id, car_id, claimant_id))
            rows = cur.fetchall()
            if rows:
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in rows]
        return []
                    
    
    # Query method in your Queries class
    def delete_car(self, car_id: str) -> bool:
        try:
            query = "DELETE FROM cars WHERE id = %s"
            with self.conn.cursor() as cur:
                cur.execute(query, (car_id,))
            self.conn.commit()
            return cur.rowcount > 0  # Returns True if a row was deleted
        except Exception as e:
            self.conn.rollback()
            raise e
        

    def close_claim(self, claim_id: str, closed_by: str, reason: str | None) -> bool:
        query = """
            UPDATE claims
            SET closed_by = %s,
                closed_date = NOW(),
                reason = %s
            WHERE claim_id = %s;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (closed_by, reason, claim_id))
                if cur.rowcount == 0:
                    return False
                self.conn.commit()
            
            # Call the insert_claim_change function with the requested parameters
            current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.insert_claim_change(
                claim_id=claim_id,
                user_name=closed_by,
                date=current_date,
                form="Closed Claim",
                fields=None  # Passing None to represent null
            )
            
            return True
        except Exception as e:
            self.conn.rollback()
            print("Error closing claim:", e)
            raise
    
    def reopen_claim(self, claim_id: str) -> bool:
        query = """
            UPDATE claims
            SET closed_by = NULL,
                closed_date = NULL,
                reason = NULL
            WHERE claim_id = %s;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id,))
                if cur.rowcount == 0:
                    return False
                self.conn.commit()
            return True
        except Exception as e:
            print(f"Error in reopen_claim: {e}")
            self.conn.rollback()
            return False
            


    def update_claim_status(self, claim_id: str, status: str) -> bool:
        query = """
            UPDATE claims
            SET status = %s
            WHERE claim_id = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (status, claim_id))
            if cur.rowcount == 0:
                return False  # claim_id not found
            self.conn.commit()
        return True
    
    def update_claim_disputed(self, claim_id: str, is_disputed=None, dispute_reason=None) -> bool:
        fields = []
        values = []

        if is_disputed is not None:
            fields.append("is_disputed = %s")
            values.append(is_disputed)

        if dispute_reason is not None:
            fields.append("dispute_reason = %s")
            values.append(dispute_reason)

        if not fields:
            return False

        query = f"""
            UPDATE claims
            SET {', '.join(fields)}
            WHERE claim_id = %s;
        """

        values.append(claim_id)

        with self.conn.cursor() as cur:
            cur.execute(query, tuple(values))
            if cur.rowcount == 0:
                return False
            self.conn.commit()

        return True

    def get_rental_by_claim(self, claim_id: str) -> dict | None:
        query = """
            SELECT total_cost
            FROM rental_agreements
            WHERE claim_id = %s
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()
            if not row:
                return None
            (total_cost,) = row
            return total_cost

    def get_storage_by_claim(self, claim_id: str) -> dict | None:
        query = """
            SELECT invoice_total
            FROM storage_forms
            WHERE claim_id = %s
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()
            if not row:
                return None
            (invoice_total,) = row
            return invoice_total
    def insert_long_hire_invoice(self, claim_id: str, amount: float, user_name: str) -> int:
        check_query = """
            SELECT id FROM long_hire_invoices WHERE claim_id = %s;
        """

        insert_query = """
            INSERT INTO long_hire_invoices (claim_id, amount, date_sent, user_name)
            VALUES (%s, %s, NULL, %s)
            RETURNING id;
        """

        update_invoice_query = """
            UPDATE long_hire_invoices
            SET amount = %s,
                user_name = %s,
                date_sent = CURRENT_DATE
            WHERE claim_id = %s
            RETURNING id;
        """

        update_claim_query = """
            UPDATE long_claims
            SET invoice_sent = TRUE,
                date_sent = CURRENT_DATE
            WHERE id = %s;
        """

        try:
            with self.conn.cursor() as cur:
                # Check if claim_id already exists
                cur.execute(check_query, (claim_id,))
                existing = cur.fetchone()

                if existing:
                    # UPDATE path: set date_sent + update all values + update long_claims
                    cur.execute(update_invoice_query, (amount, user_name, claim_id))
                    invoice_id = cur.fetchone()[0]

                    cur.execute(update_claim_query, (claim_id,))

                    if cur.rowcount == 0:
                        self.conn.rollback()
                        print("Claim ID does not exist in long_claims")
                        return 0

                else:
                    # INSERT path: keep date_sent as NULL, skip update_claim_query
                    cur.execute(insert_query, (claim_id, amount, user_name))
                    invoice_id = cur.fetchone()[0]

                self.conn.commit()
                return invoice_id

        except Exception as e:
            print(f"Error in upsert: {e}")
            self.conn.rollback()
            return 0
    def get_all_long_hire_invoices(self) -> List[Dict[str, Any]]:
        query = """
            SELECT 
                lhi.id,
                lhi.claim_id,
                lc.hirer_name,
                lhi.amount,
                lhi.date_sent,
                lhi.user_name,
                lhi.payment_date
            FROM long_hire_invoices lhi
            LEFT JOIN long_claims lc ON lhi.claim_id = lc.id
            ORDER BY lhi.date_sent DESC;
        """
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return rows
        except Exception as e:
            print(f"Error fetching long hire invoices: {e}")
            return []


    def update_daily_rate(self, long_claim_id: str, car_id: int, daily_rate: float) -> bool:
        query = """
            UPDATE long_claim_cars
            SET daily_rate = %s
            WHERE long_claim_id = %s
            AND car_id = %s
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (daily_rate, long_claim_id, car_id))
            self.conn.commit()
            return cur.rowcount > 0



    def get_daily_rates_for_claim(self, long_claim_id: str):
        query = """
            SELECT car_id, daily_rate
            FROM long_claim_cars
            WHERE long_claim_id = %s
        """
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (long_claim_id,))
            return cur.fetchall()  # returns a list of {car_id, daily_rate}
        
    def upsert_accident_claim_with_json(
    self, claim_id: str, value_column: str, value: str, json_column: str, json_data: dict | None
) -> dict | None:
        if value_column not in ["direction_before_drawing", "direction_after_drawing"]:
            return None
        if json_column not in ["json_before", "json_after"]:
            return None

        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = f"""
                INSERT INTO accident_claims (claim_id, {value_column}, {json_column})
                VALUES (%s, %s, %s)
                ON CONFLICT (claim_id)
                DO UPDATE SET
                    {value_column} = EXCLUDED.{value_column},
                    {json_column} = EXCLUDED.{json_column}
                RETURNING *;
            """
            cur.execute(query, (claim_id, value, json_data))
            print(f"Executed upsert_accident_claim_with_json for claim_id={claim_id}, value_column={value_column}, json_column={json_column}")
            self.conn.commit()
            return cur.fetchone()
        

    def update_is_long_hire(self, car_id: int, value: bool) -> dict | None:
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = """
                UPDATE cars
                SET is_long_hire = %s
                WHERE id = %s
                RETURNING *;
            """
            cur.execute(query, (value, car_id))
            self.conn.commit()
            return cur.fetchone()


    def update_is_available(self, reg_no: str, value: bool) -> dict | None:
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = """
                UPDATE cars
                SET is_available = %s
                WHERE reg_no = %s
                RETURNING *;
            """
            cur.execute(query, (value, reg_no))
            self.conn.commit()
            return cur.fetchone()
        
    def get_claim_summary(self, claim_id: str) -> dict | None:
        summary = {
            "claim": None,
            "accident_claim": None,
            "rental_agreement": None,
            "storage_form": None,
            "invoices": []
        }

        with self.conn.cursor() as cur:
            # 1. Basic claim info
            cur.execute("""
                SELECT claim_id, claimant_name, claim_type, claim_start_date, status, 
                    closed_date, closed_by, recently_deleted , is_disputed, dispute_reason
                FROM claims 
                WHERE claim_id = %s;
            """, (claim_id,))
            row = cur.fetchone()
            if not row:
                return None
            columns = [desc[0] for desc in cur.description]
            summary["claim"] = dict(zip(columns, row))

            # 2. Accident claim (driver + vehicle + checklist_vd)
            cur.execute("""
                SELECT 
                    checklist_vd,

                    -- Driver details
                    driver_full_name,
                    driver_email,
                    driver_telephone,
                    driver_address,
                    driver_postcode,
                    driver_dob,
                    driver_ni_number,
                    driver_occupation,

                    -- Vehicle details
                    client_vehicle_make,
                    client_vehicle_model,
                    client_registration,
                    client_policy_no,
                    client_cover_type,
                    client_policy_holder

                FROM accident_claims 
                WHERE claim_id = %s;
            """, (claim_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                summary["accident_claim"] = dict(zip(columns, row))

            # 3. Rental Agreement (get the one with smallest rental_agreement_id)
            cur.execute("""
                SELECT 
                    hire_vehicle_reg,
                    hire_vehicle_make,
                    hire_vehicle_model,
                    hire_vehicle_date_out,
                    hire_vehicle_date_in,
                    hire_vehicle_miles_out,
                    hire_vehicle_miles_in,
                    change_vehicle_history
                FROM rental_agreements 
                WHERE claim_id = %s
                ORDER BY rental_agreement_id ASC
                LIMIT 1;
            """, (claim_id,))
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                summary["rental_agreement"] = dict(zip(columns, row))

            # 4. Storage Form
            cur.execute("""
                SELECT storage_location_key
                FROM storage_forms 
                WHERE claim_id = %s;
            """, (claim_id,))
            row = cur.fetchone()
            if row:
                summary["storage_form"] = {"storage_location_key": row[0]}

            # 5. Invoices
            cur.execute("""
                SELECT id, invoice_datetime, info, storage_bill, rent_bill
                FROM invoice 
                WHERE claim_id = %s 
                ORDER BY invoice_datetime DESC;
            """, (claim_id,))
            rows = cur.fetchall()
            if rows:
                columns = [desc[0] for desc in cur.description]
                summary["invoices"] = [dict(zip(columns, row)) for row in rows]

        return summary
    def get_claim_lock(self, claim_id: str):
        query = """
            SELECT claim_id, locked_by, lock_expires_at
            FROM claims
            WHERE claim_id = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()

            if not row:
                return None

            return {
                "claim_id": row[0],
                "locked_by": row[1],
                "lock_expires_at": row[2]
            }
 

    def set_claim_lock(self, claim_id: str, locked_by: str, lock_expires_at):
        query = """
            UPDATE claims
            SET locked_by = %s,
                lock_expires_at = %s,
                lock_updated_at = NOW()
            WHERE claim_id = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (locked_by, lock_expires_at, claim_id))

        self.conn.commit()

    def clear_claim_lock(self, claim_id: str):
        query = """
            UPDATE claims
            SET locked_by = NULL,
                lock_expires_at = NULL,
                lock_updated_at = NOW()
            WHERE claim_id = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))

        self.conn.commit()


    def insert_fleet_history(
    self,
    hire_start: str,
    hire_end: str,
    claim_id: str,
    car_reg: str,
    miles_in: str,
    miles_out: str
):
        if miles_in == '':
            miles_in = None
        if miles_out == '':
            miles_out = None
        query = """
            INSERT INTO fleet_history 
            (hire_start, hire_end, claim_id, car_reg, miles_in, miles_out)
            VALUES (%s, %s, %s, %s, %s, %s);
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (hire_start, hire_end, claim_id, car_reg, miles_in, miles_out))
        self.conn.commit()


    def update_fleet_history(
    self,
    old_hire_start: str,
    new_hire_start: str,
    hire_end: str,
    claim_id: str,
    car_reg: str,
    miles_in: str,
    miles_out: str,
):

        print("\n" + "-" * 80)
        print("update_fleet_history()")
        print("-" * 80)

        print("RAW INPUT")
        print(f"old_hire_start : {old_hire_start}")
        print(f"new_hire_start : {new_hire_start}")
        print(f"hire_end       : {hire_end}")
        print(f"claim_id       : {claim_id}")
        print(f"car_reg        : {car_reg}")
        print(f"miles_in       : {miles_in}")
        print(f"miles_out      : {miles_out}")

        # Normalize empty miles
        if miles_in == "":
            miles_in = None

        if miles_out == "":
            miles_out = None

        print("\nNORMALIZED VALUES")
        print(f"miles_in  : {miles_in}")
        print(f"miles_out : {miles_out}")

        update_query = """
            UPDATE fleet_history
            SET
                hire_start = %s,
                hire_end = %s,
                miles_in = %s,
                miles_out = %s
            WHERE claim_id = %s
            AND car_reg = %s
            AND hire_start = %s;
        """

        update_params = (
            new_hire_start,
            hire_end,
            miles_in,
            miles_out,
            claim_id,
            car_reg,
            old_hire_start,
        )

        print("\nUPDATE PARAMETERS")
        print(update_params)

        with self.conn.cursor() as cur:

            print("Executing UPDATE...")

            cur.execute(update_query, update_params)

            print(f"Rows affected: {cur.rowcount}")

            # If no existing row found, create new one
            if cur.rowcount == 0:

                print("No existing fleet history found")
                print("Creating new fleet history entry...")

                insert_query = """
                    INSERT INTO fleet_history
                    (
                        hire_start,
                        hire_end,
                        claim_id,
                        car_reg,
                        miles_in,
                        miles_out
                    )
                    VALUES (%s, %s, %s, %s, %s, %s);
                """

                insert_params = (
                    new_hire_start,
                    hire_end,
                    claim_id,
                    car_reg,
                    miles_in,
                    miles_out,
                )

                print("\nINSERT PARAMETERS")
                print(insert_params)

                cur.execute(insert_query, insert_params)

                print("INSERT SUCCESSFUL")

            elif cur.rowcount > 1:

                print("ERROR: Multiple fleet history records updated")

                raise ValueError(
                    f"Multiple fleet history records found for "
                    f"claim_id={claim_id}, "
                    f"car_reg={car_reg}, "
                    f"hire_start={old_hire_start}"
                )

        self.conn.commit()

        print("\nCommit successful")
        print("update_fleet_history() COMPLETE")
        print("-" * 80)
    def get_all_fleet_history(self) -> list[dict]:
        query = """
            SELECT *
            FROM fleet_history
            ORDER BY hire_start DESC;
        """
        with self.conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

            if not rows:
                return []

            col_names = [desc[0] for desc in cur.description]
            return [dict(zip(col_names, row)) for row in rows]
        


    def update_ref_no(self, claim_id: str, ref_no: str) -> dict | None:
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            query = """
                UPDATE claims
                SET ref_no = %s
                WHERE claim_id = %s
                RETURNING *;
            """
            cur.execute(query, (ref_no, claim_id))
            self.conn.commit()
            return cur.fetchone()
        

            

    def update_payment_details(self, claim_id: str, payment: str | None, pay_date: str | None) -> dict | None:
        with self.conn.cursor() as cur:
            # 1. Get old values
            cur.execute(
                "SELECT payment, pay_date FROM claims WHERE claim_id = %s;",
                (claim_id,)
            )
            old = cur.fetchone()
            if not old:
                return None

            old_payment, old_pay_date = old

            # 2. Build dynamic update query
            fields = []
            values = []

            if payment is not None:
                fields.append("payment = %s")
                values.append(payment)
            if pay_date is not None:
                fields.append("pay_date = %s")
                values.append(pay_date)

            if not fields:
                return None  # Nothing to update

            values.append(claim_id)
            query = f"""
                UPDATE claims
                SET {', '.join(fields)}
                WHERE claim_id = %s
                RETURNING *;
            """
            cur.execute(query, tuple(values))
            self.conn.commit()

            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]

                # 3. Update status if pay_date was previously NULL and now set
                if old_pay_date is None and pay_date is not None:
                    self.update_claim_status(claim_id, "client paid")

                return dict(zip(columns, row))

        return None

    def update_invoice_date(self, claim_id: str, invoice_date: str) -> dict | None:
        query = """
            UPDATE claims
            SET invoice_date = %s
            WHERE claim_id = %s
            RETURNING *;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (invoice_date, claim_id))
            self.conn.commit()
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None
    
        
    def get_user_by_id(self, user_id: str) -> dict | None:
        query = """
        SELECT id, username, role, permissions
        FROM users
        WHERE id = %(user_id)s;
        """

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, {"user_id": user_id})
                row = cur.fetchone()

                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))

            return None

        except Exception as e:
            print(f"Error in get_user_by_id: {e}")
            return None

    def update_hire_vehicle_dates(self, claim_id: str, date_in: str = None, date_out: str = None, updated_by: str = None) -> dict | None:
        # First validate that the claim exists
        with self.conn.cursor() as cur:
            cur.execute("SELECT claim_id FROM claims WHERE claim_id = %s AND recently_deleted = FALSE", (claim_id,))
            if not cur.fetchone():
                print(f"Claim {claim_id} does not exist or is deleted")
                return None
        
        fields = []
        updated_fields_log = []
        params = {"claim_id": claim_id}

        if date_in is not None:
            fields.append("hire_vehicle_date_in = %(date_in)s")
            params["date_in"] = date_in
            updated_fields_log.append("hire_vehicle_date_in")

        if date_out is not None:
            fields.append("hire_vehicle_date_out = %(date_out)s")
            params["date_out"] = date_out
            updated_fields_log.append("hire_vehicle_date_out")
            
        if not fields:
            return None

        # Fallback values for the INSERT part if they are somehow missing
        params.setdefault("date_in", None)
        params.setdefault("date_out", None)

        # First, check if a rental agreement exists for this claim
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT rental_agreement_id 
                FROM rental_agreements 
                WHERE claim_id = %s
                ORDER BY rental_agreement_id ASC
                LIMIT 1;
            """, (claim_id,))
            existing = cur.fetchone()
        
        try:
            if existing:
                # Update the existing rental agreement (the one with smallest ID)
                query = f"""
                    UPDATE rental_agreements
                    SET {', '.join(fields)}
                    WHERE claim_id = %(claim_id)s
                    AND rental_agreement_id = %(rental_agreement_id)s
                    RETURNING *;
                """
                params["rental_agreement_id"] = existing[0]
                
                with self.conn.cursor() as cur:
                    cur.execute(query, params)
                    row = cur.fetchone()
                    if row:
                        self.conn.commit()
                        
                        # Log the changes
                        if updated_by:
                            current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            self.insert_claim_change(
                                claim_id=claim_id,
                                user_name=updated_by,
                                date=current_date,
                                form="Claim Dashboard",
                                fields=["Hire Vehicle Dates"]
                            )
                        
                        columns = [desc[0] for desc in cur.description]
                        return dict(zip(columns, row))
            else:
                # No rental agreement exists, insert a new one
                query = """
                    INSERT INTO rental_agreements (claim_id, hire_vehicle_date_in, hire_vehicle_date_out)
                    VALUES (%(claim_id)s, %(date_in)s, %(date_out)s)
                    RETURNING *;
                """
                
                with self.conn.cursor() as cur:
                    cur.execute(query, params)
                    row = cur.fetchone()
                    if row:
                        self.conn.commit()
                        
                        # Log the changes
                        if updated_by:
                            current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            self.insert_claim_change(
                                claim_id=claim_id,
                                user_name=updated_by,
                                date=current_date,
                                form="Claim Dashboard",
                                fields=["Hire Vehicle Dates"]
                            )
                        
                        columns = [desc[0] for desc in cur.description]
                        return dict(zip(columns, row))
            
            return None
        except Exception as e:
            print(f"Error updating/inserting hire vehicle dates: {e}")
            self.conn.rollback()
            return None
    def refresh_rental_agreements_view(self):
        try:
            with self.conn.cursor() as cur:
                cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY rental_agreements_mv;")
            self.conn.commit()
        except Exception as e:
            print(f"Error refreshing materialized view: {e}")
            self.conn.rollback()

    def add_update(self, claim_id: str, new_update: dict, user_id: int) -> bool:
        query = """
            UPDATE claims
            SET updates = COALESCE(updates, '[]'::jsonb) || %s::jsonb
            WHERE claim_id = %s;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (json.dumps([new_update]), claim_id))
            self.conn.commit()

            # 👉 extract message safely
            message = new_update.get("message", "New update added")
            notification_type = new_update.get("type", "update")

            if notification_type.lower() != "followup":
                self.broadcast_notification(
                    user_id,
                    claim_id,
                    message,
                    notification_type,
                )

            return cur.rowcount > 0
        

    def edit_update(self, claim_id: str, update_id: int, new_data: dict) -> bool:
        select_query = "SELECT updates FROM claims WHERE claim_id = %s;"
        update_query = "UPDATE claims SET updates = %s WHERE claim_id = %s;"

        with self.conn.cursor() as cur:
            cur.execute(select_query, (claim_id,))
            row = cur.fetchone()

            if not row or not row[0]:
                return False

            updates = row[0]

            found = False
            for i, item in enumerate(updates):
                if item.get("id") == update_id:
                    updates[i] = {**item, **new_data}
                    found = True
                    break

            if not found:
                return False

            cur.execute(update_query, (json.dumps(updates), claim_id))
            self.conn.commit()
            return True
        
    def get_updates(self, claim_id: str) -> list[dict]:
        query = "SELECT updates FROM claims WHERE claim_id = %s;"

        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            row = cur.fetchone()

            if not row or not row[0]:
                return []

            return row[0]
        


    def broadcast_notification(
    self,
    sender_id: int,
    title: str,
    message: str,
    notification_type: str,
) -> bool:
        try:
            # 1. Insert the notification and record WHO created it
            notif_query = """
                INSERT INTO notifications (created_by, title, message, type)
                VALUES (%s, %s, %s, %s)
                RETURNING id
            """
            with self.conn.cursor() as cur:
                cur.execute(
                    notif_query,
                    (sender_id, title, message, notification_type),
                )
                notification_id = cur.fetchone()[0]

            # 2. Link to ALL users.
            # If the user is the sender, automatically mark is_read = TRUE.
            mapping_query = """
                INSERT INTO user_notifications (notification_id, user_id, is_read)
                SELECT %s, id, CASE WHEN id = %s THEN TRUE ELSE FALSE END
                FROM users
            """
            with self.conn.cursor() as cur:
                cur.execute(mapping_query, (notification_id, sender_id))

            self.conn.commit()
            return True

        except Exception as e:
            self.conn.rollback()
            raise e
    def get_user_notifications(self, user_id: int, unread_only: bool = False):
        try:
            query = """
                SELECT 
                    n.id AS notification_id,
                    n.title,
                    n.message,
                    n.created_at,
                    n.type,
                    un.is_read,
                    un.is_cleared,
                    u.username AS created_by
                FROM user_notifications un
                JOIN notifications n 
                    ON n.id = un.notification_id
                LEFT JOIN users u 
                    ON u.id = n.created_by
                WHERE un.user_id = %s
            """

            if unread_only:
                query += " AND un.is_read = FALSE"

            query += " ORDER BY n.created_at DESC"

            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (user_id,))
                return cur.fetchall()

        except Exception as e:
            self.conn.rollback()
            print("get_user_notifications ERROR:", e)
            raise e
        
    def mark_single_as_read(self, notification_id: int, user_id: int) -> bool:
        try:
            query = """
                UPDATE user_notifications 
                SET is_read = TRUE 
                WHERE notification_id = %s AND user_id = %s
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (notification_id, user_id))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    def mark_all_as_read(self, user_id: int) -> bool:
        try:
            query = """
                UPDATE user_notifications 
                SET is_read = TRUE 
                WHERE user_id = %s AND is_read = FALSE
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    def delete_expired_notifications(self) -> int:
        try:
            # CASCADE will automatically delete the linked user_notifications rows
            query = """
                DELETE FROM notifications 
                WHERE created_at < NOW() - INTERVAL '7 days'
            """
            with self.conn.cursor() as cur:
                cur.execute(query)
                deleted_count = cur.rowcount
            self.conn.commit()
            return deleted_count
        except Exception as e:
            self.conn.rollback()
            raise e
        

    def clear_all_notifications(self, user_id: int) -> bool:
        try:
            query = """
                UPDATE user_notifications
                SET is_cleared = TRUE
                WHERE user_id = %s AND is_cleared = FALSE
            """
            with self.conn.cursor() as cur:
                cur.execute(query, (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_claim_changes_history(self, claim_id: str) -> list[dict]:
        query = """
            SELECT * 
            FROM claim_changes_history
            WHERE claim_id = %s
            ORDER BY id DESC;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (claim_id,))
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in rows]
            
    def insert_claim_change(
        self,
        claim_id: str,
        user_name: str,
        date: str,
        form: str,
        fields: list[str]
    ):
        query = """
            INSERT INTO claim_changes_history (claim_id, user_name, date, form, fields)
            VALUES (%s, %s, %s, %s, %s);
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id, user_name, date, form, fields))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            print("Error inserting claim change:", e)
            raise
    

    def update_payment_date(self, claim_id: str, payment_date: str) -> bool:
        query = """
            UPDATE long_hire_invoices
            SET payment_date = %s
            WHERE claim_id = %s;
        """

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (payment_date, claim_id))
                self.conn.commit()
                return cur.rowcount > 0

        except Exception as e:
            print(f"Error updating payment_date: {e}")
            self.conn.rollback()
            return False
        


    def get_cars_due_for_service(self, threshold: int) -> list[dict]:
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    id,
                    reg_no,
                    is_long_hire,
                    COALESCE(current_miles, 0) AS current_miles,
                    COALESCE(current_miles, 0) AS max_miles,
                    COALESCE(last_service_miles, 0) AS last_service_miles,
                    (COALESCE(current_miles, 0) - COALESCE(last_service_miles, 0)) AS miles_since_service
                FROM cars
                WHERE (COALESCE(current_miles, 0) - COALESCE(last_service_miles, 0)) > %s
                ORDER BY id ASC
            """, (threshold,))
            return cur.fetchall()


    def update_mot_doc(self, car_id: int, mot_doc: str) -> bool:
        query = """
            UPDATE cars
            SET mot_doc = %s
            WHERE id = %s;
        """

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (mot_doc, car_id))
                self.conn.commit()
                return cur.rowcount > 0

        except Exception as e:
            print(f"Error updating mot_doc: {e}")
            self.conn.rollback()
            return False



    def create_blank_offer(self, claim_id: str) -> bool:
        """Append an empty offer entry to the offers JSONB array for a claim.
        If the claim has no offer row yet, create one with an empty array + the blank entry.
        """
        empty_offer = '{"amount": null, "date": null, "status": null}'
        query = """
            INSERT INTO offer (claim_id, offers)
            VALUES (%s, %s::jsonb)
            ON CONFLICT (claim_id) DO UPDATE
                SET offers = offer.offers || EXCLUDED.offers
        """

        try:
            with self.conn.cursor() as cur:
                # Wrap in a JSON array so we can || concatenate
                cur.execute(query, (claim_id, f'[{empty_offer}]'))
                self.conn.commit()
                return cur.rowcount > 0
        except Exception as e:
            self.conn.rollback()
            print(f"Error creating offer: {e}")
            return False


    # =========================
    # OFFER - GET ALL (JOIN CLAIMS ONLY)
        # =========================
    def get_all_offers(self) -> list[dict]:
        """
        Return all offers with:
          - offers: full JSONB array of offer entries
          - latest_offer: the offer with the most recent date (computed server-side)
          - status, seen, claim_type, claimant_name, hire_storage
        """
        query = """
            SELECT
                o.claim_id,
                o.offers,
                o.status,
                o.seen,
                c.claim_type,
                c.claimant_name,
                COALESCE(i.rent_bill, 0) + COALESCE(i.storage_bill, 0) AS hire_storage,
                -- Compute latest_offer from the JSONB array (most recent date)
                CASE
                    WHEN jsonb_array_length(o.offers) > 0 THEN (
                        SELECT jsonb_build_object(
                            'amount', (elem->>'amount')::numeric,
                            'date',   elem->>'date',
                            'status', elem->>'status'
                        )
                        FROM jsonb_array_elements(o.offers) AS elem
                        WHERE elem->>'date' IS NOT NULL AND elem->>'date' != ''
                        ORDER BY (elem->>'date') DESC
                        LIMIT 1
                    )
                    ELSE NULL
                END AS latest_offer
            FROM offer o
            LEFT JOIN claims c
                ON c.claim_id = o.claim_id
            LEFT JOIN invoice i
                ON i.claim_id = o.claim_id
            ORDER BY o.claim_id DESC;
        """

        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
    # =========================
    # OFFER - UPDATE (JSONB array)
    # =========================
    def update_offer(self, claim_id: str, data: dict) -> bool:
        """
        Update an offer in the JSONB array.
        Expects data = {"offer_index": int, "offer": {"amount", "date", "status"}}.
        If offer_index is out of bounds, appends as a new offer.
        If amount/date are both null, removes the entry from the array.
        Also supports updating the top-level `status` field.
        """
        offer_index = data.get("offer_index")
        offer = data.get("offer")
        top_status = data.get("status")

        if offer_index is None or offer is None:
            # Fallback: allow setting just the top-level status
            if top_status is not None:
                query = "UPDATE offer SET status = %s WHERE claim_id = %s"
                try:
                    with self.conn.cursor() as cur:
                        cur.execute(query, (top_status, claim_id))
                        self.conn.commit()
                        return cur.rowcount > 0
                except Exception as e:
                    self.conn.rollback()
                    print(f"Error updating offer status: {e}")
                    return False
            return False

        try:
            with self.conn.cursor() as cur:
                # Fetch current offers array
                cur.execute("SELECT offers FROM offer WHERE claim_id = %s", (claim_id,))
                row = cur.fetchone()
                if not row:
                    return False

                offers = row[0] if row[0] else []

                # If out of bounds, append
                if offer_index >= len(offers):
                    offers.append(offer)
                else:
                    # If both amount and date are null, remove the entry
                    if offer.get("amount") is None and offer.get("date") is None:
                        offers.pop(offer_index)
                    else:
                        offers[offer_index] = offer

                # Build update
                set_parts = ["offers = %s"]
                params = [json.dumps(offers)]

                if top_status is not None:
                    set_parts.append("status = %s")
                    params.append(top_status)

                params.append(claim_id)
                query = f"UPDATE offer SET {', '.join(set_parts)} WHERE claim_id = %s"
                cur.execute(query, params)
                self.conn.commit()
                return cur.rowcount > 0

        except Exception as e:
            self.conn.rollback()
            print(f"Error updating offer: {e}")
            return False


    # =========================
    # CLAIM SEARCH (FOR DROPDOWN)
    # =========================
    def get_claim_search_list(self) -> list[dict]:
        query = """
            SELECT 
                claim_id,
                claimant_name,
                claim_type
            FROM claims
            ORDER BY claim_id DESC;
        """

        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            return cur.fetchall()
        


    def create_offer(
    self,
    claim_id: str,
    offer: dict,
    seen: bool = False
) -> bool:
        """
        Append a new offer entry to the offers JSONB array.
        If no offer row exists for the claim, create one.
        
        Args:
            claim_id: The claim ID
            offer: dict with keys 'amount', 'date', 'status'
            seen: whether the offer has been seen (True for Offers page, False for Invoice page)
        """
        offer_json = json.dumps(offer)
        query = """
            INSERT INTO offer (claim_id, offers, seen)
            VALUES (%s, %s::jsonb, %s)
            ON CONFLICT (claim_id) DO UPDATE
                SET offers = offer.offers || EXCLUDED.offers,
                    seen = %s
        """

        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (claim_id, f'[{offer_json}]', seen, seen))
                self.conn.commit()
                return cur.rowcount > 0

        except Exception as e:
            self.conn.rollback()
            print(f"Error creating offer: {e}")
            return False


    # Add this ONE function to your Queries class

    def broadcast_due_followups(self, sender_id: int = 1) -> Dict:
        """
        Check all claims for follow-ups due today and broadcast them.
        Run this once a day via cron job.
        """
        try:
            with self.conn.cursor() as cur:
                # Get all claims with updates
                query = """
                    SELECT claim_id, updates
                    FROM claims
                    WHERE recently_deleted = false
                    AND jsonb_array_length(updates) > 0
                """
                cur.execute(query)
                results = cur.fetchall()
                
                today = datetime.now().date()
                broadcasted_count = 0
                
                for row in results:
                    claim_id = row[0]
                    updates = row[1]
                    
                    for update in updates:
                        # Check if it's a followup with followUpDays
                        if (update.get('type') == 'followup' and 
                            update.get('followUpDays') is not None):
                            
                            # Calculate follow-up date
                            update_date = datetime.fromisoformat(update['date']).date()
                            follow_up_date = update_date + timedelta(days=update['followUpDays'])
                            
                            # If due today, broadcast
                            if follow_up_date == today:
                                title = f"Follow-up due for Claim {claim_id}"
                                message = update.get('message', 'No message provided')
                                
                                # Insert notification
                                notif_query = """
                                    INSERT INTO notifications (created_by, title, message, type)
                                    VALUES (%s, %s, %s, %s)
                                    RETURNING id
                                """
                                cur.execute(notif_query, (sender_id, title, message, 'followup'))
                                notification_id = cur.fetchone()[0]
                                
                                # Link to all users
                                mapping_query = """
                                    INSERT INTO user_notifications (notification_id, user_id, is_read)
                                    SELECT %s, id, CASE WHEN id = %s THEN TRUE ELSE FALSE END
                                    FROM users
                                """
                                cur.execute(mapping_query, (notification_id, sender_id))
                                
                                broadcasted_count += 1
                
                self.conn.commit()
            
            return {
                'success': True,
                'broadcasted': broadcasted_count,
                'message': f'Successfully broadcasted {broadcasted_count} follow-ups'
            }
            
        except Exception as e:
            self.conn.rollback()
            raise e

    def scan_and_sync_fleet_alerts(self, force: bool = False):
        """
        Scans vehicles for MOT expiry, Tax expiry, and Service Due (>7,000 miles).
        Enforces a 12-hour cycle unless force=True.
        Guarantees zero duplicate alerts using unique active index in DB.
        """
        def _parse_fleet_date(val):
            if not val:
                return None
            if isinstance(val, (date, datetime)):
                return val if isinstance(val, date) else val.date()
            val_str = str(val).strip()
            for fmt in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%Y/%m/%d'):
                try:
                    return datetime.strptime(val_str, fmt).date()
                except ValueError:
                    pass
            return None

        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                # 1. Check last scan time from meta
                cur.execute("SELECT value, updated_at FROM fleet_alert_meta WHERE key = 'last_scan_at'")
                meta = cur.fetchone()
                now_utc = datetime.now(timezone.utc)
                
                if not force and meta and meta.get('updated_at'):
                    last_scan_at = meta['updated_at']
                    if (now_utc - last_scan_at).total_seconds() < 12 * 3600:
                        return {
                            'scanned': False,
                            'reason': 'Skipped (last scan was less than 12 hours ago)',
                            'last_scan_at': last_scan_at.isoformat()
                        }

                # 2. Perform the scan
                cars = self.get_all_cars()
                today = datetime.now().date()
                new_alerts_count = 0
                
                for c in cars:
                    car_id = c.get('id')
                    reg = (c.get('reg_no') or c.get('registration') or '').strip().upper()
                    model = f"{c.get('name') or c.get('make') or ''} {c.get('model') or ''}".strip()
                    if not car_id or not reg:
                        continue

                    active_types_detected = set()

                    # MOT check
                    mot_d = _parse_fleet_date(c.get('mot_date'))
                    if mot_d:
                        diff = (mot_d - today).days
                        if diff <= 0:
                            active_types_detected.add(('mot_expired', 'expired', f"MOT Expired ({reg})", f"MOT expired on {mot_d.strftime('%d/%m/%Y')}"))
                        elif diff <= 7:
                            active_types_detected.add(('mot_warning', 'warning', f"MOT Due Soon ({reg})", f"MOT due in {diff} day{'s' if diff != 1 else ''} ({mot_d.strftime('%d/%m/%Y')})"))

                    # Road Tax check
                    tax_d = _parse_fleet_date(c.get('road_tax'))
                    if tax_d:
                        diff = (tax_d - today).days
                        if diff <= 0:
                            active_types_detected.add(('tax_expired', 'expired', f"Road Tax Expired ({reg})", f"Road Tax expired on {tax_d.strftime('%d/%m/%Y')}"))
                        elif diff <= 7:
                            active_types_detected.add(('tax_warning', 'warning', f"Road Tax Due Soon ({reg})", f"Road Tax due in {diff} day{'s' if diff != 1 else ''} ({tax_d.strftime('%d/%m/%Y')})"))

                    # Service check (> 7,000 miles)
                    curr_miles = c.get('current_miles') or 0
                    last_service_miles = c.get('last_service_miles') or 0
                    diff_miles = curr_miles - last_service_miles
                    if diff_miles > 7000:
                        active_types_detected.add(('service_due', 'service', f"Service Due ({reg})", f"Overdue by {diff_miles - 7000:,} mi ({diff_miles:,} mi since last service)"))

                    detected_type_names = {t[0] for t in active_types_detected}

                    # Resolve any alerts for this car that are no longer active
                    cur.execute("""
                        SELECT id, alert_type FROM fleet_alerts 
                        WHERE car_id = %s AND status = 'active'
                    """, (car_id,))
                    existing_active = cur.fetchall()
                    for ea in existing_active:
                        if ea['alert_type'] not in detected_type_names:
                            cur.execute("""
                                UPDATE fleet_alerts 
                                SET status = 'resolved', resolved_at = CURRENT_TIMESTAMP
                                WHERE id = %s
                            """, (ea['id'],))

                    # Insert or update active alerts (guaranteed NO duplicate rows via unique index)
                    for alert_type, severity, title, msg in active_types_detected:
                        cur.execute("""
                            INSERT INTO fleet_alerts (car_id, registration, model, alert_type, severity, title, message, status)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, 'active')
                            ON CONFLICT (car_id, alert_type) WHERE status = 'active'
                            DO UPDATE SET 
                                title = EXCLUDED.title,
                                message = EXCLUDED.message
                            RETURNING id, (xmax = 0) AS is_new
                        """, (car_id, reg, model, alert_type, severity, title, msg))
                        res = cur.fetchone()
                        if res and res['is_new']:
                            new_alerts_count += 1
                            alert_id = res['id']
                            # Map newly created alert to all users with is_read = false
                            cur.execute("""
                                INSERT INTO user_fleet_alerts (alert_id, user_id, is_read)
                                SELECT %s, id, FALSE
                                FROM users
                                ON CONFLICT (alert_id, user_id) DO NOTHING
                            """, (alert_id,))

                # 3. Update last_scan_at timestamp
                cur.execute("""
                    INSERT INTO fleet_alert_meta (key, value, updated_at)
                    VALUES ('last_scan_at', CURRENT_TIMESTAMP::text, CURRENT_TIMESTAMP)
                    ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at
                """)
                self.conn.commit()
                return {
                    'scanned': True,
                    'new_alerts': new_alerts_count,
                    'last_scan_at': datetime.now(timezone.utc).isoformat()
                }
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_user_fleet_alerts(self, user_id: int):
        """
        Returns all active fleet alerts with user's specific read status.
        """
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                query = """
                    SELECT 
                        fa.id,
                        fa.car_id,
                        fa.registration,
                        fa.model,
                        fa.alert_type,
                        fa.severity,
                        fa.title,
                        fa.message,
                        fa.status,
                        fa.created_at,
                        COALESCE(ufa.is_read, FALSE) AS is_read,
                        COALESCE(ufa.is_cleared, FALSE) AS is_cleared,
                        ufa.read_at
                    FROM fleet_alerts fa
                    LEFT JOIN user_fleet_alerts ufa 
                        ON ufa.alert_id = fa.id AND ufa.user_id = %s
                    WHERE fa.status = 'active' AND COALESCE(ufa.is_cleared, FALSE) = FALSE
                    ORDER BY 
                        CASE WHEN COALESCE(ufa.is_read, FALSE) = FALSE THEN 0 ELSE 1 END,
                        CASE 
                            WHEN fa.severity = 'expired' THEN 0 
                            WHEN fa.severity = 'warning' THEN 1 
                            ELSE 2 
                        END,
                        fa.created_at DESC
                """
                cur.execute(query, (user_id,))
                alerts = cur.fetchall()

                # Get last scan time
                cur.execute("SELECT updated_at FROM fleet_alert_meta WHERE key = 'last_scan_at'")
                meta = cur.fetchone()
                last_scan_at = meta['updated_at'].isoformat() if meta and meta.get('updated_at') else None

                unread_count = sum(1 for a in alerts if not a['is_read'])

                return {
                    'alerts': alerts,
                    'total_count': len(alerts),
                    'unread_count': unread_count,
                    'last_scan_at': last_scan_at
                }
        except Exception as e:
            self.conn.rollback()
            raise e

    def mark_single_fleet_alert_as_read(self, alert_id: int, user_id: int) -> bool:
        """
        Marks an alert as read for a specific user only.
        """
        try:
            with self.conn.cursor() as cur:
                query = """
                    INSERT INTO user_fleet_alerts (alert_id, user_id, is_read, read_at)
                    VALUES (%s, %s, TRUE, CURRENT_TIMESTAMP)
                    ON CONFLICT (alert_id, user_id) 
                    DO UPDATE SET is_read = TRUE, read_at = CURRENT_TIMESTAMP
                """
                cur.execute(query, (alert_id, user_id))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    def mark_all_fleet_alerts_as_read(self, user_id: int) -> bool:
        """
        Marks all active fleet alerts as read for a specific user only.
        """
        try:
            with self.conn.cursor() as cur:
                query = """
                    INSERT INTO user_fleet_alerts (alert_id, user_id, is_read, read_at)
                    SELECT fa.id, %s, TRUE, CURRENT_TIMESTAMP
                    FROM fleet_alerts fa
                    WHERE fa.status = 'active'
                    ON CONFLICT (alert_id, user_id)
                    DO UPDATE SET is_read = TRUE, read_at = CURRENT_TIMESTAMP
                """
                cur.execute(query, (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise e

    # ==================== REMOTE SIGNING TOKENS ====================

    def _format_signing_status(self, row: dict | None) -> dict:
        """Compute effective signing status and remaining time from a signing_tokens row."""
        if not row:
            return {"status": "not_sent"}

        now = datetime.now(timezone.utc)
        expires_at = row.get("expires_at")
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        status = row.get("status", "pending")
        days_remaining = 0
        hours_remaining = 0

        if status == "pending" and expires_at:
            diff = expires_at - now
            total_seconds = diff.total_seconds()
            if total_seconds <= 0:
                status = "expired"
            else:
                days_remaining = int(total_seconds // 86400)
                hours_remaining = max(1, int(total_seconds // 3600))

        sent_at = row.get("sent_at")
        signed_at = row.get("signed_at")

        return {
            "status": status,
            "token": str(row["token"]) if row.get("token") else None,
            "client_email": row.get("client_email"),
            "sent_by": row.get("sent_by"),
            "required_signatures": row.get("required_signatures") or [],
            "sent_at": sent_at.isoformat() if sent_at else None,
            "expires_at": expires_at.isoformat() if expires_at else None,
            "signed_at": signed_at.isoformat() if signed_at else None,
            "days_remaining": days_remaining,
            "hours_remaining": hours_remaining,
        }

    def create_signing_token(
        self,
        claim_id: str,
        rental_agreement_id: int,
        client_email: str | None = None,
        sent_by: str | None = None,
        expiry_days: int = 7,
        required_signatures: list[str] | None = None,
    ) -> dict:
        """Revoke any pending token for the agreement and create a fresh signing token."""
        allowed_sigs = [
            "hirer_signature_insurance",
            "declaration_signature",
            "liability_signature",
        ]
        def _is_valid_sig_key(key: str) -> bool:
            if key in allowed_sigs:
                return True
            if key.startswith("car_signature:"):
                idx_part = key.split(":", 1)[1]
                return idx_part.isdigit()
            return False

        sigs = [s for s in (required_signatures or allowed_sigs) if _is_valid_sig_key(s)]
        if not sigs:
            sigs = allowed_sigs

        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'revoked'
                    WHERE rental_agreement_id = %s AND status = 'pending';
                    """,
                    (rental_agreement_id,),
                )
                cur.execute(
                    """
                    INSERT INTO signing_tokens (
                        claim_id, rental_agreement_id, client_email, sent_by,
                        status, required_signatures, expires_at
                    )
                    VALUES (
                        %s, %s, %s, %s,
                        'pending', %s::jsonb, NOW() + (%s || ' days')::interval
                    )
                    RETURNING *;
                    """,
                    (
                        claim_id,
                        rental_agreement_id,
                        client_email,
                        sent_by,
                        json.dumps(sigs),
                        str(max(1, min(30, int(expiry_days)))),
                    ),
                )
                row = cur.fetchone()
                cols = [desc[0] for desc in cur.description]
                record = dict(zip(cols, row)) if not isinstance(row, dict) else row
            self.conn.commit()
            return self._format_signing_status(record)
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_signing_status_for_agreement(self, rental_agreement_id: int) -> dict:
        """Get the latest signing status for a single rental agreement."""
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM signing_tokens
                WHERE rental_agreement_id = %s
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (rental_agreement_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"status": "not_sent"}
            cols = [desc[0] for desc in cur.description]
            record = dict(zip(cols, row)) if not isinstance(row, dict) else row
            return self._format_signing_status(record)

    def get_signing_statuses_for_claim(self, claim_id: str) -> dict[int, dict]:
        """Get the latest signing status for all rental agreements in a claim."""
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT ON (rental_agreement_id) *
                FROM signing_tokens
                WHERE claim_id = %s
                ORDER BY rental_agreement_id, created_at DESC;
                """,
                (claim_id,),
            )
            rows = cur.fetchall()
            if not rows:
                return {}
            cols = [desc[0] for desc in cur.description]
            statuses = {}
            for row in rows:
                record = dict(zip(cols, row)) if not isinstance(row, dict) else row
                statuses[record["rental_agreement_id"]] = self._format_signing_status(record)
            return statuses

    def revoke_signing_token(self, rental_agreement_id: int) -> bool:
        """Revoke any pending signing link for a rental agreement."""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'revoked'
                    WHERE rental_agreement_id = %s AND status = 'pending';
                    """,
                    (rental_agreement_id,),
                )
                updated = cur.rowcount > 0
            self.conn.commit()
            return updated
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_public_signing_payload(self, token: str) -> dict | None:
        """Validate token and return safe read-only rental agreement details for client signing."""
        with self.conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    SELECT * FROM signing_tokens
                    WHERE token::text = %s
                    LIMIT 1;
                    """,
                    (token,),
                )
            except Exception:
                return None

            tok_row = cur.fetchone()
            if not tok_row:
                return None
            tok_cols = [desc[0] for desc in cur.description]
            tok_record = dict(zip(tok_cols, tok_row)) if not isinstance(tok_row, dict) else tok_row
            signing_status = self._format_signing_status(tok_record)

            cur.execute(
                """
                SELECT
                    rental_agreement_id, claim_id, valid_from, valid_till,
                    hirer_name, title, permanent_address,
                    additional_driver_name, licence_no,
                    daily_rate, policy_excess, deposit, refuelling_charge,
                    insurance_company, policy_no, insurance_dates, own_insurance_confirm,
                    hire_vehicle_reg, hire_vehicle_make, hire_vehicle_model, hire_vehicle_group,
                    hire_vehicle_date_out, hire_vehicle_date_in, hire_vehicle_rate_per_day,
                    total_cost, vat,
                    hirer_signature_terms, hirer_signature_insurance,
                    declaration_signature, liability_signature, company_signature,
                    change_vehicle_history
                FROM rental_agreements
                WHERE rental_agreement_id = %s;
                """,
                (tok_record["rental_agreement_id"],),
            )
            ra_row = cur.fetchone()
            if not ra_row:
                return None
            ra_cols = [desc[0] for desc in cur.description]
            ra_record = dict(zip(ra_cols, ra_row)) if not isinstance(ra_row, dict) else ra_row

            for k, v in list(ra_record.items()):
                if isinstance(v, (date, datetime)):
                    ra_record[k] = v.isoformat()
                elif isinstance(v, Decimal):
                    ra_record[k] = str(v)

            return {
                "signing_status": signing_status,
                "agreement": ra_record,
            }

    def complete_public_signing(self, token: str, signatures: dict) -> dict:
        """Save client signatures for a valid pending token, mark token signed, and notify staff."""
        allowed_sigs = {
            "hirer_signature_insurance",
            "declaration_signature",
            "liability_signature",
        }
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM signing_tokens
                    WHERE token::text = %s
                    FOR UPDATE;
                    """,
                    (token,),
                )
                tok_row = cur.fetchone()
                if not tok_row:
                    raise HTTPException(status_code=404, detail="Signing link not found")
                tok_cols = [desc[0] for desc in cur.description]
                tok_record = dict(zip(tok_cols, tok_row)) if not isinstance(tok_row, dict) else tok_row

                formatted = self._format_signing_status(tok_record)
                if formatted["status"] == "signed":
                    raise HTTPException(status_code=400, detail="This agreement has already been signed")
                if formatted["status"] == "revoked":
                    raise HTTPException(status_code=410, detail="This signing link has been revoked")
                if formatted["status"] == "expired":
                    cur.execute(
                        "UPDATE signing_tokens SET status = 'expired' WHERE id = %s;",
                        (tok_record["id"],),
                    )
                    self.conn.commit()
                    raise HTTPException(status_code=410, detail="This signing link has expired")

                updates = {k: v for k, v in signatures.items() if k in allowed_sigs and v}
                car_sig_updates = {}
                for k, v in signatures.items():
                    if k.startswith("car_signature:") and v:
                        idx_str = k.split(":", 1)[1]
                        if idx_str.isdigit():
                            car_sig_updates[int(idx_str)] = v

                if not updates and not car_sig_updates:
                    raise HTTPException(status_code=400, detail="At least one signature is required")

                if car_sig_updates:
                    cur.execute(
                        "SELECT change_vehicle_history FROM rental_agreements WHERE rental_agreement_id = %s;",
                        (tok_record["rental_agreement_id"],),
                    )
                    cv_row = cur.fetchone()
                    raw_history = cv_row[0] if cv_row else []
                    if isinstance(raw_history, str):
                        try:
                            raw_history = json.loads(raw_history)
                        except Exception:
                            raw_history = []
                    if not isinstance(raw_history, list):
                        raw_history = []

                    for idx, sig_url in car_sig_updates.items():
                        if 0 <= idx < len(raw_history) and isinstance(raw_history[idx], dict):
                            raw_history[idx]["car_signature"] = sig_url

                    updates["change_vehicle_history"] = json.dumps(raw_history)

                set_clause_parts = []
                for col in updates.keys():
                    if col == "change_vehicle_history":
                        set_clause_parts.append("change_vehicle_history = %(change_vehicle_history)s::jsonb")
                    else:
                        set_clause_parts.append(f"{col} = %({col})s")
                set_clause = ", ".join(set_clause_parts)
                params = {**updates, "rental_agreement_id": tok_record["rental_agreement_id"]}
                cur.execute(
                    f"""
                    UPDATE rental_agreements
                    SET {set_clause}
                    WHERE rental_agreement_id = %(rental_agreement_id)s;
                    """,
                    params,
                )

                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'signed', signed_at = NOW()
                    WHERE id = %s
                    RETURNING *;
                    """,
                    (tok_record["id"],),
                )
                updated_tok = cur.fetchone()
                updated_record = dict(zip(tok_cols, updated_tok)) if not isinstance(updated_tok, dict) else updated_tok

                current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    """
                    INSERT INTO claim_changes_history (claim_id, user_name, date, form, fields)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (
                        tok_record["claim_id"],
                        "Client (Remote Sign)",
                        current_date,
                        "Rental Agreement",
                        list(updates.keys()),
                    ),
                )

                cur.execute(
                    """
                    INSERT INTO notifications (created_by, title, message, type)
                    VALUES (NULL, %s, %s, %s)
                    RETURNING id;
                    """,
                    (
                        f"Rental Agreement Signed ({tok_record['claim_id']})",
                        f"Client signed Rental Agreement for claim {tok_record['claim_id']}.",
                        "followup",
                    ),
                )
                notif_id = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO user_notifications (notification_id, user_id, is_read)
                    SELECT %s, id, FALSE FROM users;
                    """,
                    (notif_id,),
                )

            self.conn.commit()
            return {
                "success": True,
                "claim_id": tok_record["claim_id"],
                "rental_agreement_id": tok_record["rental_agreement_id"],
                "signing_status": self._format_signing_status(updated_record),
            }
        except HTTPException:
            raise
        except Exception as e:
            self.conn.rollback()
            raise e

    # ==================== STORAGE FORM REMOTE SIGNING ====================

    def create_storage_signing_token(
        self,
        claim_id: str,
        client_email: str | None = None,
        sent_by: str | None = None,
        expiry_days: int = 7,
    ) -> dict:
        """Revoke any pending storage signing token for the claim and create a fresh one."""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'revoked'
                    WHERE claim_id = %s AND form_type = 'storage_form' AND status = 'pending';
                    """,
                    (claim_id,),
                )
                cur.execute(
                    """
                    INSERT INTO signing_tokens (
                        claim_id, rental_agreement_id, form_type, client_email, sent_by,
                        status, required_signatures, expires_at
                    )
                    VALUES (
                        %s, NULL, 'storage_form', %s, %s,
                        'pending', '["client_signature"]'::jsonb, NOW() + (%s || ' days')::interval
                    )
                    RETURNING *;
                    """,
                    (
                        claim_id,
                        client_email,
                        sent_by,
                        str(max(1, min(30, int(expiry_days)))),
                    ),
                )
                row = cur.fetchone()
                cols = [desc[0] for desc in cur.description]
                record = dict(zip(cols, row)) if not isinstance(row, dict) else row
            self.conn.commit()
            return self._format_signing_status(record)
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_signing_status_for_storage(self, claim_id: str) -> dict:
        """Get the latest signing status for a claim's storage form."""
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM signing_tokens
                WHERE claim_id = %s AND form_type = 'storage_form'
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (claim_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"status": "not_sent"}
            cols = [desc[0] for desc in cur.description]
            record = dict(zip(cols, row)) if not isinstance(row, dict) else row
            return self._format_signing_status(record)

    def revoke_storage_signing_token(self, claim_id: str) -> bool:
        """Revoke any pending storage form signing link for a claim."""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'revoked'
                    WHERE claim_id = %s AND form_type = 'storage_form' AND status = 'pending';
                    """,
                    (claim_id,),
                )
                updated = cur.rowcount > 0
            self.conn.commit()
            return updated
        except Exception as e:
            self.conn.rollback()
            raise e

    def get_public_storage_signing_payload(self, token: str) -> dict | None:
        """Validate token and return safe read-only storage form details for client signing."""
        with self.conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    SELECT * FROM signing_tokens
                    WHERE token::text = %s AND form_type = 'storage_form'
                    LIMIT 1;
                    """,
                    (token,),
                )
            except Exception:
                return None

            tok_row = cur.fetchone()
            if not tok_row:
                return None
            tok_cols = [desc[0] for desc in cur.description]
            tok_record = dict(zip(tok_cols, tok_row)) if not isinstance(tok_row, dict) else tok_row
            signing_status = self._format_signing_status(tok_record)

            cur.execute(
                """
                SELECT
                    claim_id, name, postcode, address1, address2,
                    vehicle_make, vehicle_model, registration_number,
                    date_of_recovery, storage_start_date, storage_end_date,
                    number_of_days, charges_per_day, total_storage_charge,
                    recovery_charge, subtotal, vat_amount, invoice_total,
                    client_date, client_signature, storage_location_key
                FROM storage_forms
                WHERE claim_id = %s;
                """,
                (tok_record["claim_id"],),
            )
            sf_row = cur.fetchone()
            if not sf_row:
                return None
            sf_cols = [desc[0] for desc in cur.description]
            sf_record = dict(zip(sf_cols, sf_row)) if not isinstance(sf_row, dict) else sf_row

            for k, v in list(sf_record.items()):
                if isinstance(v, (date, datetime)):
                    sf_record[k] = v.isoformat()
                elif isinstance(v, Decimal):
                    sf_record[k] = str(v)

            return {
                "signing_status": signing_status,
                "storage": sf_record,
            }

    def complete_public_storage_signing(self, token: str, client_signature_url: str) -> dict:
        """Save client signature on storage_forms for a valid pending token and notify staff."""
        if not client_signature_url:
            raise HTTPException(status_code=400, detail="Client signature is required")

        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM signing_tokens
                    WHERE token::text = %s AND form_type = 'storage_form'
                    FOR UPDATE;
                    """,
                    (token,),
                )
                tok_row = cur.fetchone()
                if not tok_row:
                    raise HTTPException(status_code=404, detail="Signing link not found")
                tok_cols = [desc[0] for desc in cur.description]
                tok_record = dict(zip(tok_cols, tok_row)) if not isinstance(tok_row, dict) else tok_row

                formatted = self._format_signing_status(tok_record)
                if formatted["status"] == "signed":
                    raise HTTPException(status_code=400, detail="This storage form has already been signed")
                if formatted["status"] == "revoked":
                    raise HTTPException(status_code=410, detail="This signing link has been revoked")
                if formatted["status"] == "expired":
                    cur.execute(
                        "UPDATE signing_tokens SET status = 'expired' WHERE id = %s;",
                        (tok_record["id"],),
                    )
                    self.conn.commit()
                    raise HTTPException(status_code=410, detail="This signing link has expired")

                cur.execute(
                    """
                    UPDATE storage_forms
                    SET client_signature = %s,
                        client_date = COALESCE(client_date, CURRENT_DATE)
                    WHERE claim_id = %s;
                    """,
                    (client_signature_url, tok_record["claim_id"]),
                )

                cur.execute(
                    """
                    UPDATE signing_tokens
                    SET status = 'signed', signed_at = NOW()
                    WHERE id = %s
                    RETURNING *;
                    """,
                    (tok_record["id"],),
                )
                updated_tok = cur.fetchone()
                updated_record = dict(zip(tok_cols, updated_tok)) if not isinstance(updated_tok, dict) else updated_tok

                current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    """
                    INSERT INTO claim_changes_history (claim_id, user_name, date, form, fields)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (
                        tok_record["claim_id"],
                        "Client (Remote Sign)",
                        current_date,
                        "Storage Form",
                        ["client_signature"],
                    ),
                )

                cur.execute(
                    """
                    INSERT INTO notifications (created_by, title, message, type)
                    VALUES (NULL, %s, %s, %s)
                    RETURNING id;
                    """,
                    (
                        f"Storage Form Signed ({tok_record['claim_id']})",
                        f"Client signed Storage & Recovery Form for claim {tok_record['claim_id']}.",
                        "followup",
                    ),
                )
                notif_id = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO user_notifications (notification_id, user_id, is_read)
                    SELECT %s, id, FALSE FROM users;
                    """,
                    (notif_id,),
                )

            self.conn.commit()
            return {
                "success": True,
                "claim_id": tok_record["claim_id"],
                "signing_status": self._format_signing_status(updated_record),
            }
        except HTTPException:
            raise
        except Exception as e:
            self.conn.rollback()
            raise e

    def check_third_party_reg_matches(
        self,
        reg_no: str,
        exclude_claim_id: str | None = None,
    ) -> list[dict]:
        """Find all non-deleted RTA claims whose third_party_registration matches reg_no ignoring whitespace and case."""
        normalized = re.sub(r"\s+", "", reg_no or "").upper()
        if not normalized:
            return []

        params: list[Any] = [normalized]
        exclude_clause = ""
        if exclude_claim_id and exclude_claim_id.strip():
            exclude_clause = "AND ac.claim_id <> %s"
            params.append(exclude_claim_id.strip())

        query = f"""
            SELECT
                ac.claim_id,
                c.claimant_name,
                c.claim_type,
                ac.accident_date,
                ac.third_party_name,
                ac.third_party_vehicle_make,
                ac.third_party_vehicle_model,
                ac.third_party_registration
            FROM accident_claims ac
            JOIN claims c ON c.claim_id = ac.claim_id
            WHERE COALESCE(c.recently_deleted, FALSE) = FALSE
              AND REGEXP_REPLACE(UPPER(COALESCE(ac.third_party_registration, '')), '\\s+', '', 'g') = %s
              {exclude_clause}
            ORDER BY c.claim_start_date DESC NULLS LAST, ac.claim_id DESC;
        """

        with self.conn.cursor() as cur:
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            if not rows:
                return []
            cols = [desc[0] for desc in cur.description]
            results = []
            for row in rows:
                rec = dict(zip(cols, row)) if not isinstance(row, dict) else dict(row)
                if isinstance(rec.get("accident_date"), (date, datetime)):
                    rec["accident_date"] = rec["accident_date"].isoformat()
                results.append(rec)
            return results