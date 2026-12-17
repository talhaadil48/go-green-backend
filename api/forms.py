from fastapi import APIRouter, HTTPException, Request, Depends, Query
from typing import Dict, Any, Optional, List
from sql.combinedQueries import Queries
from db.connection import DBConnection
from utils.hashing import hash_password
from psycopg2.errors import UniqueViolation
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from utils.jwt_handler import decode_token
from fastapi import status
from datetime import datetime,timezone,timedelta

security = HTTPBearer(
    scheme_name="Bearer",
    description="JWT Authorization header using the Bearer scheme"
)

# -------------------------------------------------------------------
# USER & AUTHENTICATION DEPENDENCIES
# -------------------------------------------------------------------

class CurrentUser(BaseModel):
    id: str
    username: str
    role: str
    permissions: dict = {}

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> CurrentUser:
    """
    Dependency that:
    1. Extracts Bearer token
    2. Validates & decodes it
    3. Returns structured CurrentUser
    """
    token = credentials.credentials

    # REPLACE with your actual token validation logic
    payload = decode_token(token)          

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return CurrentUser(
        id=payload.get("sub"),
        username=payload.get("username", ""),
        role=payload.get("role", "user"),
        permissions=payload.get("permissions", {}),
    )

router = APIRouter(
    prefix="/api",
    tags=["claims"],
    dependencies=[Depends(get_current_user)]  # ALL routes protected by default
)

public_router = APIRouter(
    prefix="/api",
    tags=["public-signing"]
)

# -------------------------------------------------------------------
# ENDPOINTS
# -------------------------------------------------------------------

@router.get("/accident-claims/check-third-party-reg")
async def check_third_party_reg(
    reg: str = Query("", description="Third-party vehicle registration to check"),
    exclude_claim_id: Optional[str] = Query(None, description="Current claim ID to exclude"),
) -> Dict[str, Any]:
    """Check if a third-party vehicle registration matches any existing RTA claims (ignoring whitespace)."""
    if not reg or not reg.strip():
        return {"matches": [], "count": 0}

    conn = DBConnection.get_connection()
    queries = Queries(conn)
    matches = queries.check_third_party_reg_matches(reg, exclude_claim_id)
    return {
        "matches": matches,
        "count": len(matches),
    }


@router.get("/accident-claims/{claim_id}")
async def get_accident_claim(claim_id: str) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    
    result = queries.get_accident_claim(claim_id)
    if not result:
        raise HTTPException(status_code=404, detail="Accident claim not found")
    
    return {
        "user_name": result.get("user_name", ""),
        "claim_id": result["claim_id"],
        "checklist_v.d": result.get("checklist_vd"),
        "checklist_pi": result.get("checklist_pi"),
        "checklist_dvla": result.get("checklist_dvla"),
        "checklist_badge": result.get("checklist_badge"),
        "checklist_recovery": result.get("checklist_recovery"),
        "checklist_hire": result.get("checklist_hire"),
        "checklist_ni_no": result.get("checklist_ni_no"),
        "checklist_storage": result.get("checklist_storage"),
        "checklist_plate": result.get("checklist_plate"),
        "checklist_licence": result.get("checklist_licence"),
        "checklist_logbook": result.get("checklist_logbook"),
        "date_of_claim": result.get("date_of_claim", ""),
        "accident_date": result.get("accident_date", ""),
        "accident_time": result.get("accident_time", ""),
        "accident_location": result.get("accident_location", ""),
        "accident_description": result.get("accident_description", ""),
        "owner_full_name": result.get("owner_full_name", ""),
        "owner_email": result.get("owner_email", ""),
        "owner_telephone": result.get("owner_telephone", ""),
        "owner_address": result.get("owner_address", ""),
        "owner_postcode": result.get("owner_postcode", ""),
        "owner_dob": result.get("owner_dob", ""),
        "owner_ni_number": result.get("owner_ni_number", ""),
        "owner_occupation": result.get("owner_occupation", ""),
        "driver_full_name": result.get("driver_full_name", ""),
        "driver_email": result.get("driver_email", ""),
        "driver_telephone": result.get("driver_telephone", ""),
        "driver_address": result.get("driver_address", ""),
        "driver_postcode": result.get("driver_postcode", ""),
        "driver_dob": result.get("driver_dob", ""),
        "driver_ni_number": result.get("driver_ni_number", ""),
        "driver_occupation": result.get("driver_occupation", ""),
        "client_vehicle_make": result.get("client_vehicle_make", ""),
        "client_vehicle_model": result.get("client_vehicle_model", ""),
        "client_registration": result.get("client_registration", ""),
        "client_policy_no": result.get("client_policy_no", ""),
        "client_cover_type": result.get("client_cover_type", ""),
        "client_policy_holder": result.get("client_policy_holder", ""),
        "third_party_name": result.get("third_party_name", ""),
        "third_party_email": result.get("third_party_email", ""),
        "third_party_telephone": result.get("third_party_telephone", ""),
        "third_party_address": result.get("third_party_address", ""),
        "third_party_postcode": result.get("third_party_postcode", ""),
        "third_party_dob": result.get("third_party_dob", ""),
        "third_party_ni_number": result.get("third_party_ni_number", ""),
        "third_party_occupation": result.get("third_party_occupation", ""),
        "third_party_vehicle_make": result.get("third_party_vehicle_make", ""),
        "third_party_vehicle_model": result.get("third_party_vehicle_model", ""),
        "third_party_registration": result.get("third_party_registration", ""),
        "third_party_policy_no": result.get("third_party_policy_no", ""),
        "third_party_policy_holder": result.get("third_party_policy_holder", ""),
        "fault_opinion": result.get("fault_opinion", ""),
        "fault_reason": result.get("fault_reason", ""),
        "road_conditions": result.get("road_conditions", ""),
        "weather_conditions": result.get("weather_conditions", ""),
        "witness1_name": result.get("witness1_name", ""),
        "witness1_address": result.get("witness1_address", ""),
        "witness1_postcode": result.get("witness1_postcode", ""),
        "witness1_telephone": result.get("witness1_telephone", ""),
        "witness2_name": result.get("witness2_name", ""),
        "witness2_address": result.get("witness2_address", ""),
        "witness2_postcode": result.get("witness2_postcode", ""),
        "witness2_telephone": result.get("witness2_telephone", ""),
        "loss_of_earnings": result.get("loss_of_earnings"),
        "employer_details": result.get("employer_details", ""),
        "print_name": result.get("print_name", ""),
        "declaration_date": result.get("declaration_date", ""),
        "client_signature": result.get("client_signature"),
        "circumstance_drawing": result.get("circumstance_drawing"),
        "direction_before_drawing": result.get("direction_before_drawing"),
        "direction_after_drawing": result.get("direction_after_drawing"),
        "json_before": result.get("json_before"),
        "json_after": result.get("json_after")
    }

@router.get("/pre-inspection-forms/{claim_id}")
async def get_pre_inspection_form(claim_id: str) -> list[Dict[str, Any]]:
    """
    Get ALL pre-inspection forms for given claim_id (multiple inspections)
    """
    conn = DBConnection.get_connection()
    queries = Queries(conn)
   
    results = queries.get_pre_inspection_form(claim_id)
   
    response_list = []
    for result in results:
        response = {
            f"condition_{i}": result.get(f"condition_{i}", "") for i in range(1, 31)
        }
        response.update({
            "user_name": result.get("user_name", ""),
            "date": result.get("date", ""),
            "customer": result.get("customer", ""),
            "detailer": result.get("detailer", ""),
            "order_number": result.get("order_number", ""),
            "year": result.get("year", ""),
            "make": result.get("make", ""),
            "model": result.get("model", ""),
            "notes": result.get("notes", ""),
            "recommendations": result.get("recommendations", ""),
            "customer_signature": result.get("customer_signature"),
            "detailer_signature": result.get("detailer_signature"),
            "base_vehicle_image": result.get("base_vehicle_image"),
            "annotated_vehicle_image": result.get("annotated_vehicle_image"),
            "claim_id": result["claim_id"],
            "inspection_id": result["inspection_id"],
        })
        response_list.append(response)
    
    return response_list

@router.get("/cancellation-forms/{claim_id}")
async def get_cancellation_form(
    claim_id: str,
    vehicle_reg: Optional[str] = Query(None, description="Filter by vehicle registration")
) -> Dict[str, Any] | list[Dict[str, Any]]:
    """Get cancellation form(s) for a claim.
    - Without vehicle_reg: returns the claim-level form (backward compatible)
    - With vehicle_reg: returns per-car form, falls back to claim-level
    - With vehicle_reg="all": returns all cancellation forms for the claim
    """
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    
    if vehicle_reg == "all":
        results = queries.get_all_cancellation_forms(claim_id)
        return [
            {
                "user_name": r.get("user_name", ""),
                "name": r.get("name", ""),
                "address": r.get("address", ""),
                "postcode": r.get("postcode", ""),
                "email": r.get("email", ""),
                "cancellation_date": r.get("cancellation_date", ""),
                "cancellation_signature": r.get("cancellation_signature"),
                "claim_id": r["claim_id"],
                "vehicle_reg": r.get("vehicle_reg")
            }
            for r in results
        ]
    
    result = queries.get_cancellation_form(claim_id, vehicle_reg)
    if not result:
        raise HTTPException(status_code=404, detail="Cancellation form not found")
    
    return {
        "user_name": result.get("user_name", ""),
        "name": result.get("name", ""),
        "address": result.get("address", ""),
        "postcode": result.get("postcode", ""),
        "email": result.get("email", ""),
        "cancellation_date": result.get("cancellation_date", ""),
        "cancellation_signature": result.get("cancellation_signature"),
        "claim_id": result["claim_id"],
        "vehicle_reg": result.get("vehicle_reg")
    }

@router.get("/storage-forms/{claim_id}")
async def get_storage_form(claim_id: str) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    
    result = queries.get_storage_form(claim_id)
    if not result:
        raise HTTPException(status_code=404, detail="Storage form not found")
    
    return {
        "user_name": result.get("user_name", ""),
        "name": result.get("name", ""),
        "postcode": result.get("postcode", ""),
        "address1": result.get("address1", ""),
        "address2": result.get("address2", ""),
        "vehicle_make": result.get("vehicle_make", ""),
        "vehicle_model": result.get("vehicle_model", ""),
        "registration_number": result.get("registration_number", ""),
        "date_of_recovery": result.get("date_of_recovery", ""),
        "storage_start_date": result.get("storage_start_date", ""),
        "storage_end_date": result.get("storage_end_date", ""),
        "number_of_days": result.get("number_of_days"),
        "charges_per_day": result.get("charges_per_day"),
        "total_storage_charge": result.get("total_storage_charge"),
        "recovery_charge": result.get("recovery_charge"),
        "subtotal": result.get("subtotal"),
        "vat_amount": result.get("vat_amount"),
        "invoice_total": result.get("invoice_total"),
        "client_date": result.get("client_date", ""),
        "owner_date": result.get("owner_date", ""),
        "client_signature": result.get("client_signature"),
        "owner_signature": result.get("owner_signature"),
        "claim_id": result["claim_id"],
        "storage_location_key": result.get("storage_location_key", ""),
        "signing_status": queries.get_signing_status_for_storage(claim_id),
    }




@router.get("/claims/{claim_id}/rental-agreements")
async def get_rental_agreements_by_claim(claim_id: str) -> Dict[str, Any]:
    """
    Get all rental agreements for a specific claim.
    
    Returns a list of rental agreements with basic info.
    """
    if not claim_id or not claim_id.strip():
        raise HTTPException(
            status_code=400,
            detail="claim_id is required and must be a non-empty string"
        )

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    try:
        results = queries.get_rental_agreements_by_claim(claim_id)
        
        if not results:
            return {
                "claim_id": claim_id,
                "rental_agreements": [],
                "count": 0,
                "message": "No rental agreements found for this claim"
            }

        signing_statuses = queries.get_signing_statuses_for_claim(claim_id)

        # Return list of agreements with basic info
        return {
            "claim_id": claim_id,
            "rental_agreements": [
                {
                    "rental_agreement_id": r["rental_agreement_id"],
                    "valid_from": r.get("valid_from", ""),
                    "valid_till": r.get("valid_till", ""),
                    "hire_vehicle_reg": r.get("hire_vehicle_reg", ""),
                    "hirer_name": r.get("hirer_name", ""),
                    "total_cost": r.get("total_cost"),
                    "user_name" : r.get("user_name", ""),
                    "signing_status": signing_statuses.get(
                        r["rental_agreement_id"], {"status": "not_sent"}
                    ),
                }
                for r in results
            ],
            "count": len(results)
        }

    except Exception as e:
        print(f"Error fetching rental agreements: {e}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.delete("/claims/{claim_id}/rental-agreements/{rental_agreement_id}")
async def delete_rental_agreement(
    claim_id: str,
    rental_agreement_id: int
) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.delete_rental_agreement(
        claim_id,
        rental_agreement_id
    )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Rental agreement not found"
        )

    return {"message": "Rental agreement deleted successfully"}


@router.get("/claims/{claim_id}/rental-agreements/{rental_agreement_id}")
async def get_rental_agreement(
    claim_id: str,
    rental_agreement_id: int
) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.get_rental_agreement(
        claim_id,
        rental_agreement_id
    )

    if not result:
        raise HTTPException(status_code=404, detail="Rental agreement not found")

    response = {
        "user_name": result.get("user_name", ""),
        "rental_agreement_id": result["rental_agreement_id"],
        "claim_id": result["claim_id"],

        # validity dates
        "valid_from": result.get("valid_from", ""),
        "valid_till": result.get("valid_till", ""),

        "hirer_name": result.get("hirer_name", ""),
        "title": result.get("title", ""),
        "permanent_address": result.get("permanent_address", ""),
        "additional_driver_name": result.get("additional_driver_name", ""),
        "licence_no": result.get("licence_no", ""),
        "date_issued": result.get("date_issued", ""),
        "expiry_date": result.get("expiry_date", ""),
        "dob": result.get("dob", ""),
        "date_test_passed": result.get("date_test_passed", ""),
        "occupation": result.get("occupation", ""),

        "daily_rate": result.get("daily_rate"),
        "policy_excess": result.get("policy_excess"),
        "deposit": result.get("deposit"),
        "refuelling_charge": result.get("refuelling_charge"),

        "insurance_company": result.get("insurance_company", ""),
        "policy_no": result.get("policy_no", ""),
        "insurance_dates": result.get("insurance_dates", ""),
        "own_insurance_confirm": result.get("own_insurance_confirm", "No"),
        "insurance_date": result.get("insurance_date", ""),
        "insurance_time": result.get("insurance_time", ""),

        "new_licence_no": result.get("new_licence_no", ""),
        "new_date_issued": result.get("new_date_issued", ""),
        "new_expiry_date": result.get("new_expiry_date", ""),
        "new_dob": result.get("new_dob", ""),
        "new_date_test_passed": result.get("new_date_test_passed", ""),
        "new_occupation": result.get("new_occupation", ""),

        "motoring_offence_3yrs": result.get("motoring_offence_3yrs", ""),
        "disqualified_5yrs": result.get("disqualified_5yrs", ""),
        "accident_3yrs": result.get("accident_3yrs", ""),
        "insurance_declined_5yrs": result.get("insurance_declined_5yrs", ""),
        "dishonesty_conviction": result.get("dishonesty_conviction", ""),

        "medical_condition1": result.get("medical_condition1", ""),
        "medical_condition2": result.get("medical_condition2", ""),
        "medical_details": result.get("medical_details", ""),

        "additional_driver_auth": result.get("additional_driver_auth", ""),

        "hire_vehicle_reg": result.get("hire_vehicle_reg", ""),
        "hire_vehicle_make": result.get("hire_vehicle_make", ""),
        "hire_vehicle_model": result.get("hire_vehicle_model", ""),
        "hire_vehicle_group": result.get("hire_vehicle_group", ""),
        "hire_vehicle_date_out": result.get("hire_vehicle_date_out", ""),
        "hire_vehicle_date_in": result.get("hire_vehicle_date_in", ""),
        "hire_vehicle_fuel_out": result.get("hire_vehicle_fuel_out", ""),
        "hire_vehicle_fuel_in": result.get("hire_vehicle_fuel_in", ""),
        "hire_vehicle_rate_per_day": result.get("hire_vehicle_rate_per_day", ""),

        "change_vehicle_reg": result.get("change_vehicle_reg", ""),
        "change_vehicle_make": result.get("change_vehicle_make", ""),
        "change_vehicle_model": result.get("change_vehicle_model", ""),
        "change_vehicle_group": result.get("change_vehicle_group", ""),
        "change_vehicle_date_out": result.get("change_vehicle_date_out", ""),
        "change_vehicle_date_in": result.get("change_vehicle_date_in", ""),
        "change_vehicle_fuel_out": result.get("change_vehicle_fuel_out", ""),
        "change_vehicle_fuel_in": result.get("change_vehicle_fuel_in", ""),

        "admin_fee": result.get("admin_fee"),
        "delivery_charge": result.get("delivery_charge"),
        "cdw_per_day": result.get("cdw_per_day"),

        "days_out": result.get("days_out"),
        "days_in": result.get("days_in"),
        "total_days": result.get("total_days"),
        "rate_per_day": result.get("rate_per_day"),

        "refuelling_total": result.get("refuelling_total"),
        "subtotal": result.get("subtotal"),
        "vat": result.get("vat"),
        "total_cost": result.get("total_cost"),

        "declaration_date": result.get("declaration_date", ""),
        "liability_date": result.get("liability_date", ""),

        "hirer_signature_terms": result.get("hirer_signature_terms"),
        "company_signature": result.get("company_signature"),
        "hirer_signature_insurance": result.get("hirer_signature_insurance"),
        "declaration_signature": result.get("declaration_signature"),
        "liability_signature": result.get("liability_signature"),

        "change_vehicle_history": result.get("change_vehicle_history", ""),

        "hire_vehicle_miles_out": result.get("hire_vehicle_miles_out", ""),
        "hire_vehicle_miles_in": result.get("hire_vehicle_miles_in", ""),
        "signing_status": queries.get_signing_status_for_agreement(rental_agreement_id),
    }

    return response

@router.post("/claims")
async def create_claim(payload: Dict[str, Any]):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    claimant_name = payload.get("claimant_name")
    claim_type    = payload.get("claim_type")
    council       = payload.get("council")
    claim_id      = payload.get("claim_id")

    if not all([claimant_name, claim_type]):
        raise HTTPException(
            status_code=400,
            detail="claimant_name, claim_type and council are required"
        )

    try:
        a = queries.insert_claim(
            claimant_name=claimant_name,
            claim_type=claim_type,
            council=council,
            claim_id=claim_id
        )
        
    except UniqueViolation:
        conn.rollback()
        raise HTTPException(
            status_code=409,
            detail="claim_id already exists"
        )
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "message": "Claim created successfully",
        "claim_id": claim_id or "auto-generated"
    }

@router.delete("/claims/{claim_id}")
async def delete_claim(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.delete_claim(claim_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Claim not found"
        )

    return {
        "message": "Claim deleted successfully",
        "claim_id": claim_id
    }

@router.get("/claims")
async def get_all_claims() -> list[Dict[str, Any]]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    return queries.get_all_claims()

@router.get("/claims/{claim_id}")
async def get_claim(claim_id: str) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.get_claim_by_id(claim_id)
    if not result:
        raise HTTPException(status_code=404, detail="Claim not found")

    return result

@router.get("/claim-documents/{claim_id}", response_model=Dict[str, Any])
async def get_claim_documents(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.get_claim_documents(claim_id)

    if not result:
        raise HTTPException(status_code=404, detail="Documents not found")

    return {
        "claim_id": result["claim_id"],
        "documents": result.get("documents", {})
    }

@router.delete("/claim-documents/{claim_id}/{doc_name}")
async def delete_claim_document(claim_id: str, doc_name: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    success = queries.delete_claim_document(claim_id, doc_name)

    if not success:
        raise HTTPException(status_code=404, detail="Document not found for this claim")

    return {
        "message": f"Document '{doc_name}' deleted successfully",
        "claim_id": claim_id
    }

class RegisterUserRequest(BaseModel):
    username: str
    password: str
    role: str

@router.post("/register")
async def register_user(
    data: RegisterUserRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    hashed_password = hash_password(data.password)

    user = queries.create_user(
        data.username,
        hashed_password,
        data.role
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already exists",
        )

    return {"message": "User created successfully"}

class ChangePasswordRequest(BaseModel):
    username: str
    new_password: str

@router.put("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    hashed_password = hash_password(data.new_password)

    success = queries.change_user_password(
        data.username,
        hashed_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return {"message": "Password updated successfully"}

@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    current_user: CurrentUser = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.delete_user(user_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return {
        "message": "User deleted successfully"
    }

class SoftDeleteClaimRequest(BaseModel):
    deleted_by: str

@router.put("/claims/{claim_id}/soft-delete")
async def soft_delete_claim(claim_id: str, request: SoftDeleteClaimRequest):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.soft_delete_claim(claim_id, request.deleted_by)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Claim not found"
        )

    return {
        "message": "Claim soft deleted successfully",
        "claim_id": claim_id,
        "deleted_by": request.deleted_by
    }

class CloseClaimRequest(BaseModel):
    closed_by: str
    reason: Optional[str] = None

@router.put("/claims/{claim_id}/close")
async def close_claim(claim_id: str, request: CloseClaimRequest):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    closed = queries.close_claim(claim_id, request.closed_by, request.reason)

    if not closed:
        raise HTTPException(
            status_code=404,
            detail="Claim not found"
        )

    return {
        "message": "Claim closed successfully",
        "claim_id": claim_id,
        "closed_by": request.closed_by
    }

@router.put("/claims/{claim_id}/reopen")
async def reopen_claim(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    reopened = queries.reopen_claim(claim_id)

    if not reopened:
        raise HTTPException(
            status_code=404,
            detail="Claim not found"
        )

    return {
        "message": "Claim reopened successfully",
        "claim_id": claim_id
    }

@router.get("/users")
async def get_all_users(
    current_user: CurrentUser = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    users = queries.get_all_non_admin_users()

    return {
        "users": users
    }

@router.get("/recently")
async def recently_deleted_claims():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    claims = queries.get_recently_deleted_claims()

    if not claims:
        return {"count": 0, "claims": []}

    return {
        "count": len(claims),
        "claims": claims
    }

@router.get("/pre-inspection-forms/inspection/{inspection_id}")
async def get_pre_inspection_form_by_inspection_id(
    inspection_id: str
) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.get_pre_inspection_form_by_inspection(inspection_id)

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Pre-inspection form not found for this inspection_id"
        )

    response = {f"condition_{i}": result.get(f"condition_{i}", "") for i in range(1, 31)}

    response.update({
        "date": result.get("date", ""),
        "customer": result.get("customer", ""),
        "detailer": result.get("detailer", ""),
        "order_number": result.get("order_number", ""),
        "year": result.get("year", ""),
        "make": result.get("make", ""),
        "model": result.get("model", ""),
        "notes": result.get("notes", ""),
        "recommendations": result.get("recommendations", ""),
        "customer_signature": result.get("customer_signature"),
        "detailer_signature": result.get("detailer_signature"),
        "base_vehicle_image": result.get("base_vehicle_image"),
        "annotated_vehicle_image": result.get("annotated_vehicle_image"),
        "claim_id": result.get("claim_id"),
        "inspection_id": result.get("inspection_id"),
    })

    return response

class InvoiceCreate(BaseModel):
    claim_id: str
    info: str
    docs: Optional[List[str]] = []
    storage_bill: Optional[float] = 0
    rent_bill: Optional[float] = 0
    user_name: str

@router.post("/invoice")
async def create_invoice(data: InvoiceCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    invoice_id = queries.insert_invoice(
        data.claim_id,
        data.info,
        data.docs,
        data.storage_bill,
        data.rent_bill,
        data.user_name
    )

    if invoice_id == 0:
        return {"success": False, "message": "Failed to create invoice"}

    return {
        "success": True,
        "invoice_id": invoice_id
    }

class InvoiceUpdate(BaseModel):
    info: str | None = None
    storage_bill: float | None = None
    rent_bill: float | None = None
    user_name: str | None = None
    payment_date: str | None = None
    payment_amount: str | None = None

@router.put("/invoice/{invoice_id}")
async def update_invoice(
    invoice_id: int,
    data: InvoiceUpdate,
    current_user: CurrentUser = Depends(get_current_user)
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updated_id = queries.update_invoice(
        invoice_id,
        data.info,
        data.storage_bill,
        data.rent_bill,
        data.user_name,
        data.payment_date,
        data.payment_amount,
        current_user.username
    )

    if updated_id == 0:
        return {
            "success": False,
            "message": "Nothing updated or invoice not found"
        }

    return {
        "success": True,
        "invoice_id": updated_id
    }






class InvoiceDatetimeUpdate(BaseModel):
    invoice_datetime: datetime


@router.put("/invoice/{invoice_id}/datetime")
async def update_invoice_datetime(
    invoice_id: int,
    data: InvoiceDatetimeUpdate,
    current_user: CurrentUser = Depends(get_current_user)
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updated = queries.update_invoice_datetime(
        invoice_id,
        data.invoice_datetime
    )

    if updated == 0:
        return {"success": False, "message": "Invoice not found"}

    return {"success": True, "invoice_id": updated}




@router.get("/invoice")
async def get_all_invoices():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    invoices = queries.get_all_invoices()

    return {
        "success": True,
        "count": len(invoices),
        "data": invoices
    }

@router.get("/invoice/{claim_id}")
async def get_invoices(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    invoices = queries.get_invoices_by_claim_id(claim_id)

    return {
        "success": True,
        "count": len(invoices),
        "data": invoices
    }

@router.put("/claims/{claim_id}")
async def update_claim(
    claim_id: str, 
    payload: Dict[str, Any],
    current_user: CurrentUser = Depends(get_current_user)  # Inject the current user here
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    valid_fields = ["claimant_name", "council", "claim_type", "pay_date", "claim_start_date", "invoice_date"]
    update_data = {k: payload[k] for k in valid_fields if k in payload}

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="At least one valid field must be provided"
        )

    try:
        # Pass the username to the database function
        updated = queries.update_claim_dynamic(
            claim_id, 
            update_data, 
            updated_by=current_user.username
        )

        if not updated:
            raise HTTPException(
                status_code=404,
                detail=f"Claim with id {claim_id} not found"
            )

        # If pay_date is updated for a vehicle damage claim (Stage 3: Client Paid), automatically close the claim
        if update_data.get("pay_date"):
            claim_info = queries.get_claim_by_id(claim_id)
            if claim_info and (claim_info.get("claim_type") or "").lower() == "vehicle damage":
                queries.close_claim(claim_id, current_user.username or "System", "Vehicle damage claim settled/paid")

    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Claim updated successfully", "claim_id": claim_id}


class CarCreate(BaseModel):
    model: Optional[str] = None
    name: Optional[str] = None
    reg_no: Optional[str] = None
    attributes: Optional[List[str]] = []

@router.post("/car")
async def create_car(payload: CarCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.insert_car(
            payload.model,
            payload.name,
            payload.reg_no,
            payload.attributes if payload.attributes is not None else []
        )
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": "Car created successfully"
    }

class CarUpdate(BaseModel):
    model: Optional[str] = None
    name: Optional[str] = None
    service_time: Optional[str] = None
    attributes: Optional[List[str]] = None
    mot_date: Optional[str] = None
    road_tax: Optional[str] = None
    current_miles: Optional[int] = None
    last_service_miles: Optional[int] = None
    last_miles_in: Optional[int] = None
    ownership: Optional[str] = None
    ownership_amount: Optional[float] = None

@router.put("/car/{car_id}")
async def update_car(car_id: int, payload: CarUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    update_data = payload.model_dump(exclude_unset=True) if hasattr(payload, "model_dump") else payload.dict(exclude_unset=True)

    try:
        updated = queries.update_car(car_id, update_data)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))

    if not updated:
        raise HTTPException(status_code=404, detail="Car not found")

    return {
        "success": True,
        "message": "Car updated successfully"
    }

@router.delete("/car/{car_id}")
async def delete_car(car_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.delete_car(car_id)
    if deleted:
        return {
            "success": True,
            "message": "Car deleted successfully"
        }
    else:
        return {
            "success": False,
            "message": f"No car found with id {car_id}"
        }

@router.get("/car/{car_id}")
async def get_car_by_id(car_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    car = queries.get_car_by_id(car_id)
    if not car:
        raise HTTPException(status_code=404, detail="Car not found")

    return {
        "success": True,
        "data": car
    }

@router.get("/cars")
async def get_all_cars():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    cars = queries.get_all_cars()

    return {
        "success": True,
        "count": len(cars),
        "data": cars
    }

@router.get("/cars/free/count")
async def get_non_long_hire_cars_count():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    count = queries.get_non_long_hire_cars_count()

    return {
        "success": True,
        "count": count
    }

@router.get("/cars/free")
async def get_free_cars():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    cars = queries.get_free_cars()

    return {
        "success": True,
        "count": len(cars),
        "data": cars
    }

@router.get("/cars/available")
async def get_available_cars():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    cars = queries.get_available_cars()

    return {
        "success": True,
        "count": len(cars),
        "data": cars
    }

# ---------------------- LONG CLAIMS ----------------------

class LongClaimCreate(BaseModel):
    starting_date: Optional[str] = None
    ending_date: Optional[str] = None
    hirer_name: Optional[str] = None

@router.post("/long-claim")
async def create_long_claim(payload: LongClaimCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    if not payload.starting_date:
        payload.starting_date = None
    if not payload.ending_date:
        payload.ending_date = None

    long_claim_id = queries.insert_long_claim(
        payload.starting_date,
        payload.ending_date,
        payload.hirer_name
    )

    return {
        "success": True,
        "long_claim_id": long_claim_id
    }

class LongClaimUpdate(BaseModel):
    long_claim_id: str
    starting_date: Optional[str] = None
    ending_date: Optional[str] = None
    hirer_name: Optional[str] = None

@router.put("/long-claim")
async def update_long_claim(payload: LongClaimUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    if not payload.starting_date:
        payload.starting_date = None
    if not payload.ending_date:
        payload.ending_date = None

    queries.update_long_claim(
        payload.long_claim_id,
        payload.starting_date,
        payload.ending_date,
        payload.hirer_name
    )

    return {
        "success": True,        
        "message": "Long claim updated successfully"
    }

class LongClaimCarAction(BaseModel):
    car_id: int

@router.post("/long-claim/{long_claim_id}/add-car")
async def add_car_to_long_claim(long_claim_id: str, payload: LongClaimCarAction):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    queries.add_car_to_long_claim(long_claim_id, payload.car_id)

    return {
        "success": True,
        "message": "Car added to long claim"
    }

@router.delete("/long-claim/{long_claim_id}/remove-car/{car_id}")
async def remove_car_from_long_claim(long_claim_id: str, car_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    queries.remove_car_from_long_claim(long_claim_id, car_id)

    return {
        "success": True,
        "message": "Car removed from long claim"
    }

@router.get("/long-claims")
async def get_all_long_claims():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    claims = queries.get_all_long_claims()

    return {
        "success": True,
        "count": len(claims),
        "data": claims
    }

# ---------------------- CLAIMANT ----------------------

class ClaimantCreate(BaseModel):
    claimant_id: Optional[str] = None
    ref_no: Optional[str] = None
    long_claim_id: str
    car_id: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    miles: Optional[float] = None
    name: Optional[str] = None
    location: Optional[str] = None
    delivery_charges: Optional[float] = 0

@router.post("/claimant")
async def create_claimant(payload: ClaimantCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    try:
        claimant_id = queries.insert_claimant(
            payload.long_claim_id,
            payload.car_id,
            payload.start_date,
            payload.end_date,
            payload.miles,
            payload.name,
            payload.location,
            payload.delivery_charges or 0,
            payload.claimant_id,
            payload.ref_no
        )

        return {
            "success": True,
            "claimant_id": claimant_id
        }

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

class ClaimantUpdate(BaseModel):
    claimant_id: Optional[str] = None
    ref_no: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    miles: Optional[float] = None
    name: Optional[str] = None
    location: Optional[str] = None
    delivery_charges: Optional[float] = None

@router.put("/claimant/{claimant_id}")
async def update_claimant(claimant_id: int, payload: ClaimantUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    try:
        update_data = payload.model_dump(exclude_unset=True)

        if not update_data:
            return {"success": True, "message": "No updates provided"}

        queries.update_claimant(claimant_id, update_data)

        return {
            "success": True,
            "message": "Claimant updated successfully"
        }

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

@router.get("/claimants/refs/long_claims")
async def get_long_claims_by_refs(ref_nos: List[str] = Query(..., description="List of reference numbers")):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    raw_data = queries.get_long_claims_for_refs(ref_nos=ref_nos)

    formatted_data = {
        str(row["ref_no"]): row["long_claim_ids"] 
        for row in raw_data
    }

    return {
        "success": True,
        "data": formatted_data
    }

@router.delete("/claimant/{claimant_id}")
async def delete_claimant(claimant_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    deleted = queries.delete_claimant(claimant_id)
    if deleted:
        return {"success": True, "message": "Claimant deleted successfully"}
    else:
        return {"success": False, "message": "Claimant not found"}

@router.get("/claimant/{claimant_id}")
async def get_claimant_by_id(claimant_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_claimant(claimant_id=claimant_id)

    return {
        "success": True,
        "count": len(data),
        "data": data
    }

@router.get("/claimants")
async def get_all_claimants():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_all_claimants()

    return {
        "success": True,
        "count": len(data),
        "data": data
    }

# ---------------------- HIRE CHECKLIST ----------------------

@router.get("/long-claim/{long_claim_id}/cars")
async def get_cars_for_long_claim(long_claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_cars_by_long_claim(long_claim_id)

    return {
        "success": True,
        "count": len(data),
        "data": data
    }

@router.get("/car/{car_id}/claimants/{claim_id}")
async def get_claimants_for_car(car_id: int, claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_claimants_by_car(car_id, claim_id)

    return {
        "success": True,
        "count": len(data),
        "data": data
    }

@router.get("/long-hire/{long_claim_id}/claimants")
async def get_claimants_for_claim(long_claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_claimants_for_claim(long_claim_id)

    claimants_by_car = {}
    for claimant in data:
        car_id = claimant['car_id']
        if car_id not in claimants_by_car:
            claimants_by_car[car_id] = []
        claimants_by_car[car_id].append(claimant)

    return {
        "success": True,
        "count": len(data),
        "data": claimants_by_car
    }

@router.get("/long-claims/{claim_id}")
async def get_long_claim_by_id(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    claim = queries.get_long_claim_by_id(claim_id)
    if not claim:
        return {
            "success": False,
            "message": f"Long claim with id {claim_id} not found"
        }

    return {
        "success": True,
        "data": claim
    }

@router.put("/long-claim/{long_claim_id}/mark-invoice")
async def mark_invoice(long_claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updated = queries.mark_invoice(long_claim_id)
    if updated:
        return {"success": True, "message": "Invoice marked as true"}
    else:
        return {"success": False, "message": "Long claim not found"}
    
@router.put("/long-claims/{claim_id}/restore")
async def restore_claim(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    restored = queries.restore_claim(claim_id)
    if restored == 0:
        return {"success": False, "message": "Claim not found"}
    return {"success": True, "message": f"Claim {claim_id} restored successfully."}

@router.delete("/long-claims/{claim_id}/delete")
async def delete_long_claim(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    deleted = queries.delete_long_claim(claim_id)
    if deleted == 0:
        return {"success": False, "message": "Claim not found"}
    return {"success": True, "message": f"Claim {claim_id} deleted permanently."}

@router.patch("/long-claims/{claim_id}/mark-deleted")
async def mark_recently_deleted(claim_id: str, payload: Dict[str, str]):
    deleted_by = payload.get("deleted_by")
    if not deleted_by:
        raise HTTPException(status_code=400, detail="deleted_by is required")

    conn = DBConnection.get_connection()
    queries = Queries(conn)
    
    try:
        updated = queries.mark_as_recently_deleted(claim_id, deleted_by)
        if updated == 0:
            raise HTTPException(status_code=404, detail="Claim not found")
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    
    return {"success": True, "message": f"Claim {claim_id} marked as recently deleted by {deleted_by}."}

@router.get("/long/soft-deleted")
async def get_soft_deleted_long_claims():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    claims = queries.get_soft_deleted_long_claims()

    return {
        "success": True,
        "count": len(claims),
        "data": claims
    }

@router.get("/hire-checklists/{long_claim_id}/{car_id}/{claimant_id}")
async def get_hire_checklists(
    long_claim_id: str,
    car_id: int,
    claimant_id: int
) -> List[Dict[str, Any]]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    results = queries.get_hire_checklists(
        long_claim_id=long_claim_id,
        car_id=car_id,
        claimant_id=claimant_id
    )

    response_list = []

    for result in results:
        item = {
            **{f"condition_{i}": result.get(f"condition_{i}", "") for i in range(1, 31)},
            "date": result.get("date", ""),
            "customer": result.get("customer", ""),
            "detailer": result.get("detailer", ""),
            "order_number": result.get("order_number", ""),
            "year": result.get("year", ""),
            "make": result.get("make", ""),
            "model": result.get("model", ""),
            "notes": result.get("notes", ""),
            "recommendations": result.get("recommendations", ""),
            "customer_signature": result.get("customer_signature"),
            "detailer_signature": result.get("detailer_signature"),
            "base_vehicle_image": result.get("base_vehicle_image"),
            "annotated_vehicle_image": result.get("annotated_vehicle_image"),
            "long_claim_id": result["long_claim_id"],
            "car_id": result["car_id"],
            "claimant_id": result["claimant_id"],
            "inspection_id": result["inspection_id"],
        }
        response_list.append(item)

    return response_list

@router.put("/claims/{claim_id}/restore")
async def restore_claim(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    restored = queries.restore_short_claim(claim_id)

    if not restored:
        raise HTTPException(
            status_code=409,
            detail="Claim not found"
        )

    return {
        "message": "Claim restored successfully",
        "claim_id": claim_id
    }

@router.put("/claims/{claim_id}/status")
async def update_claim_status_api(claim_id: str, payload: Dict[str, str]):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    status = payload.get("status")
    if not status:
        raise HTTPException(status_code=400, detail="status is required")

    try:
        updated = queries.update_claim_status(claim_id, status)
        if not updated:
            raise HTTPException(status_code=404, detail="claim_id not found")
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Status updated successfully", "claim_id": claim_id, "status": status}

@router.put("/claims/{claim_id}/disputed")
async def update_claim_disputed_api(claim_id: str, payload: Dict[str, Any]):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    is_disputed = payload.get("is_disputed")
    dispute_reason = payload.get("dispute_reason")

    if is_disputed is None and dispute_reason is None:
        raise HTTPException(
            status_code=400,
            detail="At least one of is_disputed or dispute_reason is required"
        )

    try:
        updated = queries.update_claim_disputed(claim_id, is_disputed, dispute_reason)
        if not updated:
            raise HTTPException(status_code=404, detail="claim_id not found")
        
        # If marked as disputed, automatically close the claim
        if is_disputed:
            queries.close_claim(claim_id, "System (Disputed)", dispute_reason or "Claim marked as disputed")
        elif is_disputed is False:
            queries.reopen_claim(claim_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "message": "Claim updated successfully",
        "claim_id": claim_id,
        "is_disputed": is_disputed,
        "dispute_reason": dispute_reason
    }

@router.get("/claim-bill/{claim_id}")
async def get_claim_bill(claim_id: str) -> Dict[str, Any]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    rental = queries.get_rental_by_claim(claim_id)
    storage = queries.get_storage_by_claim(claim_id)

    return {
        "rental": rental,
        "storage": storage
    }

class LongHireInvoiceCreate(BaseModel):
    claim_id: str
    amount: float
    user_name: str

@router.post("/long_hire_invoice")
async def create_long_hire_invoice(data: LongHireInvoiceCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    invoice_id = queries.insert_long_hire_invoice(
        data.claim_id,
        data.amount,
        data.user_name
    )

    if invoice_id == 0:
        return {"success": False, "message": "Failed to create invoice"}

    return {"success": True, "invoice_id": invoice_id}

@router.get("/long_hire_invoice")
async def get_all_long_hire_invoices():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    invoices = queries.get_all_long_hire_invoices()

    return {
        "success": True,
        "count": len(invoices),
        "data": invoices
    }

@router.get("/long-claim/{long_claim_id}/daily-rates")
async def get_daily_rates(long_claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_daily_rates_for_claim(long_claim_id)

    rates = {item['car_id']: item['daily_rate'] or 0 for item in data}

    return {
        "success": True,
        "data": rates
    }

class DailyRateUpdate(BaseModel):
    car_id: int
    daily_rate: float

@router.put("/long-claim/{long_claim_id}/daily-rate")
async def update_daily_rate(long_claim_id: str, body: DailyRateUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updated = queries.update_daily_rate(
        long_claim_id,
        body.car_id,
        body.daily_rate
    )

    return {
        "success": updated
    }

@router.put("/accident-claims/{claim_id}/direction")
async def update_drawing_direction(
    claim_id: str,
    request: Request
) -> Dict[str, Any]:
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    direction_type = data.get("type")
    value = data.get("value")
    json_data = data.get("json_data")

    if direction_type not in ["before", "after"]:
        raise HTTPException(status_code=400, detail="type must be 'before' or 'after'")
    if value is None:
        raise HTTPException(status_code=400, detail="value is required")

    value_column = "direction_before_drawing" if direction_type == "before" else "direction_after_drawing"
    json_column = "json_before" if direction_type == "before" else "json_after"

    conn = DBConnection.get_connection()
    queries = Queries(conn)
    result = queries.upsert_accident_claim_with_json(
        claim_id, value_column, value, json_column, json_data
    )

    return {
        "claim_id": claim_id,
        "updated_value_column": value_column,
        "value": value,
    }

@router.put("/cars/{car_id}/long")
async def update_long_hire(
    car_id: int,
    request: Request
) -> Dict[str, Any]:

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    value = data.get("value")

    if value not in [True, False]:
        raise HTTPException(status_code=400, detail="value must be true or false")

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.update_is_long_hire(car_id, value)

    if not result:
        raise HTTPException(status_code=404, detail="Car not found")

    return {
        "car_id": car_id,
        "is_long_hire": value
    }

@router.put("/cars/availability/{reg_no}")
async def update_availability(
    reg_no: str,
    request: Request
) -> Dict[str, Any]:

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    value = data.get("value")

    if value not in [True, False]:
        raise HTTPException(status_code=400, detail="value must be true or false")

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.update_is_available(reg_no, value)

    if not result:
        raise HTTPException(status_code=404, detail="Car not found")

    return {
        "reg_no": reg_no,
        "is_available": value
    }

@router.get("/summary/{claim_id}", response_model=Dict[str, Any])
async def get_claim_summary(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    result = queries.get_claim_summary(claim_id)
    if not result:
        raise HTTPException(status_code=404, detail="Claim not found")

    return result

class ClaimLockRequest(BaseModel):
    locked_by: str

@router.get("/claims/{claim_id}/lock")
async def get_claim_lock_status(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    print(f"[GET] claim_id: {claim_id}")

    claim = queries.get_claim_lock(claim_id)
    if not claim:
        print("[GET] Claim not found")
        raise HTTPException(status_code=404, detail="Claim not found")

    now = datetime.now(timezone.utc)

    locked_by = claim.get("locked_by")
    expires_at = claim.get("lock_expires_at")

    is_locked = False

    if locked_by and expires_at:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at > now:
            print("[GET] Lock ACTIVE")
            is_locked = True
        else:
            print("[GET] Lock EXPIRED → clearing")
            queries.clear_claim_lock(claim_id)
            locked_by = None
    else:
        print("[GET] No lock present")

    return {
        "claim_id": claim_id,
        "locked": is_locked,
        "locked_by": locked_by,
        "lock_expires_at": expires_at if is_locked else None
    }



LOCK_DURATION_SECONDS = 300  
@router.put("/claims/{claim_id}/lock")
async def update_claim_lock(
    claim_id: str,
    update: ClaimLockRequest,
    current_user: CurrentUser = Depends(get_current_user)
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=LOCK_DURATION_SECONDS)

    print(f"[LOCK] request by {update.locked_by} for {claim_id}")

    claim = queries.get_claim_lock(claim_id)
    if not claim:
        print("[LOCK] Claim not found")
        raise HTTPException(status_code=404, detail="Claim not found")

    existing_user = claim.get("locked_by")
    existing_expiry = claim.get("lock_expires_at")

    if existing_expiry and existing_expiry.tzinfo is None:
        existing_expiry = existing_expiry.replace(tzinfo=timezone.utc)

    # ❗ CONFLICT CONDITION
    if (
        existing_user
        and existing_user != update.locked_by
        and existing_expiry
        and existing_expiry > now
    ):
        print(f"[LOCK] BLOCKED (owned by {existing_user})")
        return {
            "success": False,
            "message": "Claim already locked by another user",
            "locked_by": existing_user,
            "lock_expires_at": existing_expiry
        }

    print("[LOCK] GRANTED / REFRESHED")

    queries.set_claim_lock(
        claim_id=claim_id,
        locked_by=update.locked_by,
        lock_expires_at=expires_at
    )

    return {
        "success": True,
        "claim_id": claim_id,
        "locked_by": update.locked_by,
        "lock_expires_at": expires_at
    }


@router.delete("/claims/{claim_id}/lock")
async def unlock_claim(
    claim_id: str,
    current_user: CurrentUser = Depends(get_current_user)
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    print(f"[UNLOCK] request by {current_user.username} for {claim_id}")

    claim = queries.get_claim_lock(claim_id)

    if not claim:
        print("[UNLOCK] Claim not found")
        raise HTTPException(status_code=404, detail="Claim not found")

    print("[UNLOCK] clearing lock")

    queries.clear_claim_lock(claim_id)

    return {
        "success": True,
        "claim_id": claim_id,
        "locked": False,
        "locked_by": None,
        "lock_expires_at": None
    }


@router.get("/fleet-history", response_model=None)
async def get_all_fleet_history():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    print("Fetching all fleet history")

    history = queries.get_all_fleet_history()

    return {
        "count": len(history),
        "data": history
    }

@router.put("/claims/ref-no/{claim_id}")
async def update_ref_no(
    claim_id: str,
    request: Request
) -> Dict[str, Any]:

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    ref_no = data.get("ref_no")

    if not ref_no:
        raise HTTPException(status_code=400, detail="ref_no is required")

    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.update_ref_no(claim_id, ref_no)

    if not result:
        raise HTTPException(status_code=404, detail="Claim not found")

    return {
        "claim_id": claim_id,
        "ref_no": ref_no
    }

class PaymentUpdate(BaseModel):
    payment: Optional[str] = None
    pay_date: Optional[str] = None

@router.put("/claims/{claim_id}/payment")
async def update_payment_details(claim_id: str, payment_update: PaymentUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updated = queries.update_payment_details(
        claim_id,
        payment_update.payment,
        payment_update.pay_date
    )

    if not updated:
        raise HTTPException(status_code=404, detail="Claim not found")

    # If pay_date is updated for a vehicle damage claim (Stage 3: Client Paid), automatically close the claim
    if payment_update.pay_date:
        claim_info = queries.get_claim_by_id(claim_id)
        if claim_info and (claim_info.get("claim_type") or "").lower() == "vehicle damage":
            queries.close_claim(claim_id, "System (Paid)", "Vehicle damage claim settled/paid")

    return {"message": "Payment details updated successfully"}

class HireVehicleDatesUpdate(BaseModel):
    date_in: Optional[str] = None
    date_out: Optional[str] = None

@router.put("/claims/{claim_id}/hire-vehicle-dates")
async def update_hire_vehicle_dates(
    claim_id: str, 
    payload: HireVehicleDatesUpdate,
    current_user: CurrentUser = Depends(get_current_user)  # Inject current user
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    print(f"Received request to update hire vehicle dates for claim_id: {claim_id} with payload: {payload.dict()} by user: {current_user.username}")
    # Check if neither date_in nor date_out is present in the payload


    # Pass the username from current_user to the updated_by parameter
    updated = queries.update_hire_vehicle_dates(
        claim_id=claim_id,
        date_in=payload.date_in,
        date_out=payload.date_out,
        updated_by=current_user.username
    )

    if not updated:
        raise HTTPException(status_code=404, detail="Claim not found")

    return {"message": "Hire vehicle dates updated successfully"}


@router.post("/claims/{claim_id}/updates")
async def add_update(
    claim_id: str,
    payload: dict,
    current_user: CurrentUser = Depends(get_current_user)
):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    new_update = payload.get("update")

    if not new_update:
        raise HTTPException(status_code=400, detail="update is required")

    required_fields = ["id", "message", "date", "user"]
    for field in required_fields:
        if field not in new_update:
            raise HTTPException(status_code=400, detail=f"{field} is required")

    updated = queries.add_update(claim_id, new_update, current_user.id)

    if not updated:
        raise HTTPException(status_code=404, detail="Claim not found")

    return {"message": "Update added successfully"}

@router.put("/claims/{claim_id}/updates/{update_id}")
async def edit_update(claim_id: str, update_id: int, payload: dict):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    new_data = payload.get("update")

    if not new_data:
        raise HTTPException(status_code=400, detail="update is required")

    updated = queries.edit_update(claim_id, update_id, new_data)

    if not updated:
        raise HTTPException(status_code=404, detail="Update not found")

    return {"message": "Update edited successfully"}

@router.get("/claims/{claim_id}/updates")
async def get_updates(claim_id: str):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    updates = queries.get_updates(claim_id)

    return {
        "count": len(updates),
        "data": updates
    }

class BroadcastCreate(BaseModel):
    sender_id: int
    title: str
    message: str

@router.post("/notifications/broadcast")
async def create_broadcast(payload: BroadcastCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.broadcast_notification(
            payload.sender_id,
            payload.title,
            payload.message
        )
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": "Notification broadcasted successfully"
    }

@router.get("/notifications/users/{user_id}")
async def get_notifications(user_id: int, unread_only: bool = Query(False, description="Fetch only unread notifications")):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        data = queries.get_user_notifications(user_id, unread_only)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "data": data
    }

@router.patch("/notifications/{notification_id}/users/{user_id}/read")
async def mark_single_read(notification_id: int, user_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.mark_single_as_read(notification_id, user_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": "Notification marked as read"
    }

@router.patch("/notifications/users/{user_id}/read-all")
async def mark_all_read(user_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.mark_all_as_read(user_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": f"All notifications marked as read for user {user_id}"
    }

@router.delete("/notifications/expired")
async def clean_expired_notifications():
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        deleted_count = queries.delete_expired_notifications()
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": f"Successfully deleted {deleted_count} expired notifications"
    }

@router.patch("/notifications/users/{user_id}/clear")
async def clear_all_notifications(user_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.clear_all_notifications(user_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": "All notifications cleared for user"
    }

# ==================== FLEET ALERTS ENDPOINTS ====================

@router.get("/fleet/alerts")
async def get_fleet_alerts(user_id: int = Query(..., description="User ID"), force: bool = Query(False, description="Force 12-hour sync")):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        # Run 12-hour sync if elapsed or forced
        queries.scan_and_sync_fleet_alerts(force=force)
        # Fetch alerts with read status for this user
        data = queries.get_user_fleet_alerts(user_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "data": data
    }

@router.patch("/fleet/alerts/{alert_id}/users/{user_id}/read")
async def mark_single_fleet_alert_read(alert_id: int, user_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.mark_single_fleet_alert_as_read(alert_id, user_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": "Fleet alert marked as read"
    }

@router.patch("/fleet/alerts/users/{user_id}/read-all")
async def mark_all_fleet_alerts_read(user_id: int):
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        queries.mark_all_fleet_alerts_as_read(user_id)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "message": f"All fleet alerts marked as read for user {user_id}"
    }

@router.post("/fleet/alerts/sync")
async def force_fleet_alerts_sync():
    conn = DBConnection.get_connection()
    queries = Queries(conn)
    try:
        res = queries.scan_and_sync_fleet_alerts(force=True)
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "success": True,
        "data": res
    }

@router.get("/claims/{claim_id}/history")
async def get_claim_history(claim_id: str) -> list[Dict[str, Any]]:
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    result = queries.get_claim_changes_history(claim_id)

    return result

class ClaimChangeCreate(BaseModel):
    user_name: str
    date: str
    form: str
    fields: List[str]

@router.post("/claims/{claim_id}/history")
async def create_claim_history(claim_id: str, data: ClaimChangeCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    queries.insert_claim_change(
        claim_id=claim_id,
        user_name=data.user_name,
        date=data.date,
        form=data.form,
        fields=data.fields
    )

    return {"message": "Claim change history added successfully"}


class PaymentUpdate(BaseModel):
    claim_id: str
    payment_date: str | None

@router.post("/long_hire_invoice/update_payment_date")
async def update_payment_date(data: PaymentUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    success = queries.update_payment_date(
        data.claim_id,
        data.payment_date
    )

    if not success:
        return {"success": False, "message": "No record found or update failed"}

    return {"success": True, "message": "Payment date updated"}

@router.put("/cars/{car_id}/sync-service-miles")
async def sync_car_service_miles(car_id: int):
    conn = DBConnection.get_connection()
    
    try:
        queries = Queries(conn)
        updated_car = queries.sync_last_service_miles(car_id)
        
        if not updated_car:
            return {
                "success": False,
                "message": "Car not found"
            }
            
        # Commit the transaction to save the UPDATE
        conn.commit()

        return {
            "success": True,
            "data": updated_car
        }
    except Exception as e:
        conn.rollback() # Rollback on error
        return {
            "success": False,
            "error": str(e)
        }
    


class MotDocUpdate(BaseModel):
    car_id: int
    mot_doc: str | None

@router.post("/car/upload_mot_doc")
async def upload_mot_doc(data: MotDocUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    success = queries.update_mot_doc(
        data.car_id,
        data.mot_doc
    )

    if not success:
        return {"success": False, "message": "Car not found or update failed"}

    return {"success": True, "message": "MOT document link updated"}



class OfferCreate(BaseModel):
    claim_id: str


@router.post("/offers/create")
async def create_offer(data: OfferCreate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    success = queries.create_blank_offer(data.claim_id)

    if not success:
        return {
            "success": False,
            "message": "Offer already exists or failed"
        }

    return {
        "success": True,
        "message": "Blank offer created"
    }



@router.get("/offers")
async def get_offers():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_all_offers()

    return {
        "success": True,
        "data": data
    }


class OfferEntry(BaseModel):
    amount: float | None = None
    date: str | None = None
    status: str | None = None


class OfferUpdate(BaseModel):
    offer_index: int
    offer: OfferEntry
    status: str | None = None


@router.put("/offers/{claim_id}")
async def update_offer(claim_id: str, data: OfferUpdate):
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    update_data = {
        "offer_index": data.offer_index,
        "offer": data.offer.model_dump(),
    }
    if data.status is not None:
        update_data["status"] = data.status

    success = queries.update_offer(claim_id, update_data)

    if not success:
        return {
            "success": False,
            "message": "Offer not found or nothing updated"
        }

    return {
        "success": True,
        "message": "Offer updated"
    }


@router.get("/claims-search")
async def search_claims():
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    data = queries.get_claim_search_list()

    return {
        "success": True,
        "data": data
    }



class OfferCreate(BaseModel):
    claim_id: str
    offer: OfferEntry
    seen: bool = False
    
@router.post("/offers")
async def create_offer(data: OfferCreate):
    """Mark an offer as paid (from InvoiceManagment). Appends to the offers JSON array."""
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    success = queries.create_offer(
        claim_id=data.claim_id,
        offer=data.offer.model_dump(),
        seen=data.seen
    )

    if not success:
        return {
            "success": False,
            "message": "Offer already exists or failed"
        }

    return {
        "success": True,
        "message": "Offer created"
    }


@public_router.get("/public/sign/rental-agreement/{token}")
async def get_public_rental_agreement_for_signing(token: str) -> Dict[str, Any]:
    """Public endpoint for clients opening a remote signing link."""
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    payload = queries.get_public_signing_payload(token)
    if not payload:
        raise HTTPException(status_code=404, detail="Signing link not found or invalid")

    return payload


@public_router.get("/public/sign/storage/{token}")
async def get_public_storage_form_for_signing(token: str) -> Dict[str, Any]:
    """Public endpoint for clients opening a remote storage form signing link."""
    conn = DBConnection.get_connection()
    queries = Queries(conn)

    payload = queries.get_public_storage_signing_payload(token)
    if not payload:
        raise HTTPException(status_code=404, detail="Signing link not found or invalid")

    return payload



