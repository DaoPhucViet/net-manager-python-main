"""
Unit Tests cho BillingService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import BillingService


def test_create_invoice():
    """Test tạo hóa đơn"""
    print("Testing create_invoice...")
    service = BillingService()
    
    # Test với session_id không tồn tại
    result = service.create_invoice(session_id=999)
    print(f"Result (session not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Create invoice test completed")


def test_pay_invoice():
    """Test thanh toán hóa đơn"""
    print("\nTesting pay_invoice...")
    service = BillingService()
    
    # Test với invoice_id không tồn tại
    result = service.pay_invoice(invoice_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Pay invoice test completed")


def test_get_invoice():
    """Test lấy thông tin hóa đơn"""
    print("\nTesting get_invoice...")
    service = BillingService()
    
    # Test với invoice_id không tồn tại
    result = service.get_invoice(invoice_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get invoice test completed")


def test_get_unpaid_invoices():
    """Test lấy hóa đơn chưa thanh toán"""
    print("\nTesting get_unpaid_invoices...")
    service = BillingService()
    
    result = service.get_unpaid_invoices()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get unpaid invoices test completed")


def test_apply_promotion():
    """Test áp dụng khuyến mãi"""
    print("\nTesting apply_promotion...")
    service = BillingService()
    
    # Test với ID không tồn tại
    result = service.apply_promotion(invoice_id=999, promotion_id=1)
    print(f"Result (invoice not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Apply promotion test completed")


def test_cancel_invoice():
    """Test hủy hóa đơn"""
    print("\nTesting cancel_invoice...")
    service = BillingService()
    
    # Test với invoice_id không tồn tại
    result = service.cancel_invoice(invoice_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Cancel invoice test completed")


def test_create_recharge_invoice():
    """Test tạo hóa đơn nạp tiền"""
    print("\nTesting create_recharge_invoice...")
    service = BillingService()
    
    # Test với customer_id không tồn tại
    result = service.create_recharge_invoice(customer_id=999, amount=100000)
    print(f"Result (customer not found): {result}")
    assert result['status'] == 'error'
    
    # Test với amount không hợp lệ
    result = service.create_recharge_invoice(customer_id=1, amount=-100)
    print(f"Result (invalid amount): {result}")
    assert result['status'] == 'error'
    
    print("✓ Create recharge invoice test completed")


def test_get_customer_invoices():
    """Test lấy hóa đơn của khách hàng"""
    print("\nTesting get_customer_invoices...")
    service = BillingService()
    
    result = service.get_customer_invoices(customer_id=1)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get customer invoices test completed")


if __name__ == "__main__":
    print("=" * 50)
    print("BillingService Unit Tests")
    print("=" * 50)
    
    try:
        test_create_invoice()
        test_pay_invoice()
        test_get_invoice()
        test_get_unpaid_invoices()
        test_apply_promotion()
        test_cancel_invoice()
        test_create_recharge_invoice()
        test_get_customer_invoices()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
