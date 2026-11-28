namespace SampleApp.Data
{
    public class AppDbContext
    {
        public System.Collections.Generic.List<Order> Orders { get; set; } = new();
    }

    public class Order
    {
        public int Id { get; set; }
        public int CustomerId { get; set; }
        public int Quantity { get; set; }
        public decimal Amount { get; set; }
        public string Status { get; set; }
        public int CreatedHours { get; set; }
    }
}
