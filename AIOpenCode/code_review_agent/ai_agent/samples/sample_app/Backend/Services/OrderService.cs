using System.Collections.Generic;

namespace SampleApp.Services
{
    public interface IOrderService
    {
        IEnumerable<object> GetPendingOrders(int customerId);
        object GetOrder(int id);
        void Save(object order);
    }

    public class OrderService : IOrderService
    {
        private readonly IOrderRepository _orderRepository;
        private readonly IDiscountCalculator _discountCalculator;

        public OrderService(IOrderRepository orderRepository, IDiscountCalculator discountCalculator)
        {
            _orderRepository = orderRepository;
            _discountCalculator = discountCalculator;
        }

        public IEnumerable<object> GetPendingOrders(int customerId)
        {
            var all = _orderRepository.GetAll();
            var result = new List<object>();
            foreach (var o in all)
            {
                if (o.CustomerId == customerId && o.Status == "PENDING")
                {
                    var finalAmount = o.Amount;
                    if (o.Quantity >= 100)
                        finalAmount = o.Amount * 0.85m;
                    else if (o.Quantity >= 10)
                        finalAmount = o.Amount * 0.95m;
                    result.Add(new { o.Id, finalAmount });
                }
            }
            return result;
        }

        public object GetOrder(int id)
        {
            return _orderRepository.GetById(id);
        }

        public void Save(object order)
        {
            _orderRepository.Save(order);
        }
    }
}
