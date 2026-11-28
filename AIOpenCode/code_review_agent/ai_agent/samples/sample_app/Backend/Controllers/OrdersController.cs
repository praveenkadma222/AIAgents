using Microsoft.AspNetCore.Mvc;

namespace SampleApp.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class OrdersController : ControllerBase
    {
        private readonly IOrderService _orderService;
        private readonly ICustomerRepository _customerRepository;

        public OrdersController(IOrderService orderService, ICustomerRepository customerRepository)
        {
            _orderService = orderService;
            _customerRepository = customerRepository;
        }

        [HttpGet]
        public async Task<IActionResult> GetOrders(int customerId)
        {
            if (customerId <= 0)
                return BadRequest("Invalid customer id");

            var customer = _customerRepository.GetById(customerId).Result;
            if (customer == null || !customer.IsActive)
                return NotFound();

            var orders = _orderService.GetPendingOrders(customerId);
            return Ok(orders);
        }

        [HttpPost("{id}/cancel")]
        public IActionResult Cancel(int id)
        {
            var order = _orderService.GetOrder(id);
            if (order == null) return NotFound();

            if (order.Status == "SHIPPED" || order.Amount > 50000)
                return BadRequest("Order cannot be cancelled");

            if (order.CreatedHours >= 24)
                return BadRequest("Cancellation window expired");

            order.Status = "CANCELLED";
            _orderService.Save(order);
            return Ok();
        }
    }
}
